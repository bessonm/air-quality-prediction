
import sys
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from air_quality_prediction.storage import (
    list_files,
    read_csv,
    write_csv,
    write_json,
)

REFERENCE_STATION = "75114001"

VARIABLES = {
    "T": "temperature",
    "TD": "dew_point",
    "U": "humidity",
    "RR1": "precipitation",
    "FF": "wind_speed",
    "DD": "wind_direction",
    "PSTAT": "station_pressure",
    "PMER": "sea_level_pressure",
    "GLO": "solar_radiation",
    "INS": "sunshine_duration",
}

METADATA = [
    "NUM_POSTE",
    "NOM_USUEL",
    "LAT",
    "LON",
    "ALTI",
    "AAAAMMJJHH",
]

EXPECTED_COLUMNS = (
    METADATA
    + list(VARIABLES)
    + ["Q" + c for c in VARIABLES]
)

# ==========================================
# 1. EXTRACT - S3 RAW
# ==========================================

files = [
    key for key in list_files("raw/meteofrance/")
    if key.lower().endswith((".csv.gz", ".csv"))
]

if not files:
    raise RuntimeError("No weather files found")

frames = []

for key in files:

    print(f"[READ] {key}")

    df = read_csv(
        key,
        sep=";",
        low_memory=False,
        usecols=lambda c: c in EXPECTED_COLUMNS,
        dtype={
            "NUM_POSTE": "string",
            "AAAAMMJJHH": "string",
        },
    )

    frames.append(df)

weather = pd.concat(frames, ignore_index=True)
raw_rows = len(weather)

print(f"Raw rows: {raw_rows:,}")

# ==========================================
# 2. NORMALIZATION
# ==========================================

weather["date"] = pd.to_datetime(
    weather["AAAAMMJJHH"],
    format="%Y%m%d%H",
    utc=True,
    errors="coerce",
)

weather = weather.rename(columns={
    "NUM_POSTE": "station_id",
    "NOM_USUEL": "station_name",
    "LAT": "latitude",
    "LON": "longitude",
    "ALTI": "altitude",
})

weather = weather.dropna(
    subset=["date", "station_id"]
).copy()

quality_report = {}

# ==========================================
# 3. QUALITY FILTERING
# ==========================================

for raw_column, clean_column in VARIABLES.items():

    if raw_column not in weather.columns:
        weather[clean_column] = np.nan
        print(f"[WARNING] Missing: {raw_column}")
        continue

    values = pd.to_numeric(
        weather[raw_column],
        errors="coerce",
    )

    before = int(values.notna().sum())

    quality_column = "Q" + raw_column

    if quality_column in weather.columns:

        quality = pd.to_numeric(
            weather[quality_column],
            errors="coerce",
        )

        values = values.where(
            quality.isin([0, 1])
        )

    else:
        print(
            f"[WARNING] Missing quality column: "
            f"{quality_column}"
        )

    if raw_column == "U":
        values = values.where(
            values.between(0, 100)
        )

    elif raw_column == "DD":
        values = values.where(
            values.between(0, 360)
        )

    elif raw_column == "INS":
        values = values.where(
            values.between(0, 60)
        )

    elif raw_column in ["RR1", "FF", "GLO"]:
        values = values.where(values >= 0)

    weather[clean_column] = values

    after = int(values.notna().sum())

    quality_report[clean_column] = {
        "available_before": before,
        "available_after": after,
        "removed": before - after,
    }

    print(
        f"[QUALITY] {clean_column}: "
        f"{before:,} -> {after:,}"
    )

# ==========================================
# 4. WIND DIRECTION
# ==========================================

angle = np.deg2rad(weather["wind_direction"])

weather["wind_direction_sin"] = np.sin(angle)
weather["wind_direction_cos"] = np.cos(angle)

calm = weather["wind_speed"].eq(0)

weather.loc[
    calm,
    ["wind_direction_sin", "wind_direction_cos"]
] = np.nan

# ==========================================
# 5. DEDUPLICATION
# ==========================================

numeric_columns = [
    c for c in VARIABLES.values()
    if c != "wind_direction"
] + [
    "wind_direction_sin",
    "wind_direction_cos",
]

station_metadata = [
    "station_name",
    "latitude",
    "longitude",
    "altitude",
]

aggregation = {
    column: "mean"
    for column in numeric_columns
}

aggregation.update({
    column: "first"
    for column in station_metadata
})

before_duplicates = len(weather)

weather = (
    weather.groupby(
        ["date", "station_id"],
        as_index=False,
    )
    .agg(aggregation)
    .sort_values(["date", "station_id"])
)

duplicates_removed = (
    before_duplicates - len(weather)
)

weather["wind_direction"] = (
    np.degrees(
        np.arctan2(
            weather["wind_direction_sin"],
            weather["wind_direction_cos"],
        )
    ) + 360
) % 360

# ==========================================
# 6. LOAD - S3 STAGING
# ==========================================

write_csv(
    weather,
    "staging/weather_observed/hourly.csv",
)

# ==========================================
# 7. REFERENCE STATION
# ==========================================

reference = weather[
    weather["station_id"] == REFERENCE_STATION
].copy()

if reference.empty:
    raise RuntimeError("Reference station not found")

reference = (
    reference
    .set_index("date")
    .sort_index()
    .asfreq("h")
)

reference_coverage = {}

print("\n--- MONTSOURIS COVERAGE ---")

for column in numeric_columns:

    coverage = float(
        reference[column].notna().mean()
    )

    reference_coverage[column] = coverage

    print(f"{column}: {coverage:.2%}")

# ==========================================
# 8. LOAD - CURATED HOURLY
# ==========================================

hourly = reference[
    numeric_columns + ["wind_direction"]
].copy()

write_csv(
    hourly.reset_index(),
    "curated/hourly/weather.csv",
)

# ==========================================
# 9. DAILY AGGREGATION
# ==========================================

daily = hourly.resample("D").agg({
    "temperature": ["mean", "min", "max"],
    "dew_point": "mean",
    "humidity": ["mean", "min", "max"],
    "precipitation": "sum",
    "wind_speed": ["mean", "max"],
    "station_pressure": "mean",
    "sea_level_pressure": "mean",
    "solar_radiation": "sum",
    "sunshine_duration": "sum",
    "wind_direction_sin": "mean",
    "wind_direction_cos": "mean",
})

daily.columns = [
    "_".join(column)
    for column in daily.columns
]

# Prevent missing observations from becoming zero
for column in [
    "precipitation",
    "solar_radiation",
    "sunshine_duration",
]:

    daily[f"{column}_sum"] = (
        hourly[column]
        .resample("D")
        .sum(min_count=24)
    )

# Daily coverage
for column in numeric_columns:

    daily[f"{column}_coverage"] = (
        hourly[column]
        .resample("D")
        .count() / 24
    )

# Circular mean of wind direction
daily["wind_direction_mean"] = (
    np.degrees(
        np.arctan2(
            daily["wind_direction_sin_mean"],
            daily["wind_direction_cos_mean"],
        )
    ) + 360
) % 360

# ==========================================
# 10. LOAD - CURATED DAILY
# ==========================================

write_csv(
    daily.reset_index(),
    "curated/daily/weather.csv",
)

# ==========================================
# 11. QUALITY REPORT
# ==========================================

report = {
    "execution_date": datetime.now(
        timezone.utc
    ).isoformat(),
    "source_files": files,
    "raw_rows": raw_rows,
    "clean_rows": len(weather),
    "duplicates_removed": duplicates_removed,
    "stations": int(
        weather["station_id"].nunique()
    ),
    "reference_station": REFERENCE_STATION,
    "reference_station_name": "PARIS-MONTSOURIS",
    "start_date": hourly.index.min(),
    "end_date": hourly.index.max(),
    "hourly_rows": len(hourly),
    "daily_rows": len(daily),
    "variable_quality": quality_report,
    "reference_station_coverage": reference_coverage,
}

write_json(
    report,
    "metadata/weather_quality.json",
)

print("\n--- WEATHER TRANSFORMATION SUMMARY ---")
print(f"Raw rows: {raw_rows:,}")
print(f"Clean rows: {len(weather):,}")
print(f"Duplicates removed: {duplicates_removed:,}")
print(f"Hourly rows: {len(hourly):,}")
print(f"Daily rows: {len(daily):,}")
print("Weather transformation completed.")
