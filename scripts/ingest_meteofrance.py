
import sys
import io
import hashlib
from pathlib import Path
from datetime import datetime, timezone

import requests
import pandas as pd
import boto3

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from air_quality_prediction.storage import (
    BUCKET_NAME,
    REGION,
    write_json,
)

# ==========================================
# 1. CONFIGURATION
# ==========================================

DATASET_ID = "6569b4473bedf2e7abad3b72"

API_URL = (
    "https://www.data.gouv.fr/api/1/datasets/"
    f"{DATASET_ID}/"
)

DEPARTMENT = "75"
REFERENCE_STATION = "75114001"

now = datetime.now(timezone.utc)

period = f"{now.year - 1}-{now.year}"

resource_title = (
    f"HOR_departement_{DEPARTMENT}_periode_{period}"
)

filename = (
    f"H_{DEPARTMENT}_latest-{period}.csv.gz"
)

key = f"raw/meteofrance/{filename}"

s3 = boto3.client("s3", region_name=REGION)

print("--- METEO-FRANCE INGESTION ---")

# ==========================================
# 2. FIND OFFICIAL RESOURCE
# ==========================================

response = requests.get(
    API_URL,
    timeout=60,
)

response.raise_for_status()

dataset = response.json()

resources = [
    resource
    for resource in dataset["resources"]
    if resource_title.lower()
    in resource.get("title", "").lower()
]

if len(resources) != 1:
    raise RuntimeError(
        f"Expected one resource for {resource_title}, "
        f"found {len(resources)}"
    )

resource = resources[0]

url = resource["url"]

print(f"[OK] Resource: {resource['title']}")
print(f"[URL] {url}")

# ==========================================
# 3. CHECK FOR UPDATE
# ==========================================

old_object = None

try:
    old_object = s3.get_object(
        Bucket=BUCKET_NAME,
        Key=key,
    )

except s3.exceptions.NoSuchKey:
    pass

# ==========================================
# 4. DOWNLOAD LATEST FILE
# ==========================================

response = requests.get(
    url,
    timeout=(30, 180),
)

response.raise_for_status()

content = response.content

checksum = hashlib.sha256(
    content
).hexdigest()

print(f"Downloaded: {len(content):,} bytes")

# ==========================================
# 5. VALIDATE FILE
# ==========================================

weather = pd.read_csv(
    io.BytesIO(content),
    compression="gzip",
    sep=";",
    low_memory=False,
    dtype={
        "NUM_POSTE": str,
        "AAAAMMJJHH": str,
    },
)

required_columns = {
    "NUM_POSTE",
    "AAAAMMJJHH",
    "T",
    "U",
    "RR1",
    "FF",
    "DD",
}

missing = required_columns - set(weather.columns)

if missing:
    raise ValueError(
        f"Missing columns: {missing}"
    )

reference = weather[
    weather["NUM_POSTE"].eq(REFERENCE_STATION)
].copy()

if reference.empty:
    raise RuntimeError(
        "Montsouris station not found"
    )

dates = pd.to_datetime(
    reference["AAAAMMJJHH"],
    format="%Y%m%d%H",
    utc=True,
    errors="raise",
)

print(f"Raw rows: {len(weather):,}")
print(f"Montsouris rows: {len(reference):,}")
print(f"First observation: {dates.min()}")
print(f"Last observation: {dates.max()}")

# ==========================================
# 6. COMPARE WITH EXISTING FILE
# ==========================================

changed = True

if old_object is not None:

    old_content = old_object["Body"].read()

    old_checksum = hashlib.sha256(
        old_content
    ).hexdigest()

    if old_checksum == checksum:
        changed = False

    else:

        previous = pd.read_csv(
            io.BytesIO(old_content),
            compression="gzip",
            sep=";",
            usecols=["NUM_POSTE", "AAAAMMJJHH"],
            dtype=str,
        )

        previous = previous[
            previous["NUM_POSTE"].eq(
                REFERENCE_STATION
            )
        ]

        old_dates = pd.to_datetime(
            previous["AAAAMMJJHH"],
            format="%Y%m%d%H",
            utc=True,
            errors="raise",
        )

        print(f"Previous end date: {old_dates.max()}")

        if not set(old_dates).issubset(set(dates)):
            raise RuntimeError(
                "New file would remove existing timestamps"
            )

        if dates.max() < old_dates.max():
            raise RuntimeError(
                "New file is older than existing file"
            )

# ==========================================
# 7. UPDATE S3 RAW
# ==========================================

if changed:

    s3.put_object(
        Bucket=BUCKET_NAME,
        Key=key,
        Body=content,
        ContentType="application/gzip",
        Metadata={
            "sha256": checksum
        },
    )

    remote = s3.head_object(
        Bucket=BUCKET_NAME,
        Key=key,
    )

    if remote["ContentLength"] != len(content):
        raise RuntimeError("Upload size mismatch")

    print(f"[OK] Updated {key}")

else:

    print("[SKIP] File already up to date")

# ==========================================
# 8. QUALITY REPORT
# ==========================================

report = {
    "execution_date": now.isoformat(),
    "source": "Meteo-France",
    "resource_id": resource["id"],
    "source_url": url,
    "department": DEPARTMENT,
    "reference_station": REFERENCE_STATION,
    "raw_rows": len(weather),
    "reference_station_rows": len(reference),
    "start_date": dates.min(),
    "end_date": dates.max(),
    "sha256": checksum,
    "size_bytes": len(content),
    "updated": changed,
    "raw_key": key,
}

write_json(
    report,
    "metadata/meteofrance_ingestion.json",
)

print("\nMeteo-France ingestion completed.")
