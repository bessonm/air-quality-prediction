
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone
from tempfile import TemporaryDirectory

import boto3
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from air_quality_prediction.geodair import GeodairClient
from air_quality_prediction.storage import (
    BUCKET_NAME,
    REGION,
    write_json,
)

# ==========================================
# 1. CONFIGURATION
# ==========================================

LOOKBACK_DAYS = 7

POLLUTANTS = {
    "no2": "03",
    "pm25": "39",
}

DEPARTMENT = "75"
DATA_TYPE = "a1"

s3 = boto3.client("s3", region_name=REGION)

now = datetime.now(timezone.utc)

end = now.replace(
    hour=0,
    minute=0,
    second=0,
    microsecond=0,
)

start = end - timedelta(days=LOOKBACK_DAYS)

run_id = now.strftime("%Y%m%dT%H%M%S%fZ")

report = {
    "execution_date": now.isoformat(),
    "run_id": run_id,
    "source": "Geodair",
    "department": DEPARTMENT,
    "data_type": DATA_TYPE,
    "start_date": start.isoformat(),
    "end_date": end.isoformat(),
    "pollutants": {},
}

print("--- GEODAIR INCREMENTAL INGESTION ---")
print(f"Start: {start}")
print(f"End: {end}")

# ==========================================
# 2. EXISTING GEODAIR CLIENT
# ==========================================

with GeodairClient(
    env_path=ROOT / ".env",
    min_request_interval=15,
    poll_interval=15,
    max_download_attempts=10,
) as client:

    with TemporaryDirectory() as temp_dir:

        for pollutant, code in POLLUTANTS.items():

            print(f"\n[API] Downloading {pollutant.upper()}")

            # ==================================
            # 3. DOWNLOAD RAW CSV
            # ==================================

            path = client.download_measurements_csv(
                date_debut=start.strftime(
                    "%d/%m/%Y %H:%M"
                ),
                date_fin=end.strftime(
                    "%d/%m/%Y %H:%M"
                ),
                type_donnee=DATA_TYPE,
                polluant=code,
                departement=DEPARTMENT,
                directory=temp_dir,
                filename=f"{pollutant}.csv",
            )

            if path.stat().st_size == 0:
                raise RuntimeError(
                    f"Empty export: {pollutant}"
                )

            # ==================================
            # 4. BASIC DATA QUALITY
            # ==================================

            df = pd.read_csv(
                path,
                sep=";",
                low_memory=False,
            )

            required_columns = {
                "Date de début",
                "code site",
                "valeur",
                "validité",
            }

            missing = required_columns - set(df.columns)

            if missing:
                raise ValueError(
                    f"Missing columns: {missing}"
                )

            if df.empty:
                raise RuntimeError(
                    f"No measurements: {pollutant}"
                )

            dates = pd.to_datetime(
                df["Date de début"],
                errors="raise",
            )

            print(f"Rows: {len(df):,}")
            print(f"Stations: {df['code site'].nunique()}")
            print(f"First measurement: {dates.min()}")
            print(f"Last measurement: {dates.max()}")

            # ==================================
            # 5. UPLOAD ORIGINAL CSV TO S3
            # ==================================

            key = (
                f"raw/geodair/incremental/"
                f"{run_id}/{pollutant}.csv"
            )

            s3.upload_file(
                str(path),
                BUCKET_NAME,
                key,
                ExtraArgs={
                    "ContentType": "text/csv"
                },
            )

            remote = s3.head_object(
                Bucket=BUCKET_NAME,
                Key=key,
            )

            if remote["ContentLength"] != path.stat().st_size:
                raise RuntimeError(
                    f"Upload size mismatch: {key}"
                )

            print(f"[OK] {key}")

            report["pollutants"][pollutant] = {
                "code": code,
                "rows": len(df),
                "stations": int(
                    df["code site"].nunique()
                ),
                "first_measurement": dates.min(),
                "last_measurement": dates.max(),
                "size_bytes": path.stat().st_size,
                "raw_key": key,
            }

# ==========================================
# 6. QUALITY REPORT
# ==========================================

report["status"] = "success"

write_json(
    report,
    f"metadata/geodair/{run_id}.json",
)

write_json(
    report,
    "metadata/geodair_latest.json",
)

print("\n--- INGESTION SUMMARY ---")

for pollutant, info in report["pollutants"].items():
    print(
        f"{pollutant.upper()}: "
        f"{info['rows']:,} measurements"
    )

print("\nGeodair ingestion completed.")
