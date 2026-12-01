
import sys
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from air_quality_prediction.storage import (
    list_files,
    read_csv,
    write_csv,
    write_json,
)

# ==========================================
# 1. CONFIGURATION
# ==========================================

STATIONS = {
    "no2": [
        "FR04004",
        "FR04014",
        "FR04037",
        "FR04060",
    ],
    "pm25": [
        "FR04004",
        "FR04055",
        "FR04143",
    ],
}

COLUMNS = [
    "Date de début",
    "code site",
    "valeur",
    "validité",
]

report = {
    "execution_date": datetime.now(
        timezone.utc
    ).isoformat(),
    "pollutants": {},
}

hourly_datasets = {}
daily_datasets = {}

all_files = list_files("raw/geodair/")

# ==========================================
# 2. PROCESS EACH POLLUTANT
# ==========================================

for pollutant, stations in STATIONS.items():

    print(f"\n--- {pollutant.upper()} ---")

    # ======================================
    # 3. IDENTIFY SOURCE FILES
    # ======================================

    historical_files = sorted([
        key for key in all_files
        if "/incremental/" not in key
        and Path(key).name.startswith(
            f"{pollutant}_"
        )
        and key.lower().endswith(".csv")
    ])

    incremental_files = sorted([
        key for key in all_files
        if "/incremental/" in key
        and Path(key).name == f"{pollutant}.csv"
    ])

    files = historical_files + incremental_files

    if not files:
        raise RuntimeError(
            f"No files found for {pollutant}"
        )

    print(f"Historical files: {len(historical_files)}")
    print(f"Incremental files: {len(incremental_files)}")

    # ======================================
    # 4. EXTRACT FROM S3
    # ======================================

    frames = []

    for source_rank, key in enumerate(files):

        print(f"[READ] {key}")

        df = read_csv(
            key,
            sep=";",
            low_memory=False,
            usecols=COLUMNS,
        )

        df["source_rank"] = source_rank

        frames.append(df)

    pollution = pd.concat(
        frames,
        ignore_index=True,
    )

    raw_rows = len(pollution)

    # ======================================
    # 5. NORMALIZATION
    # ======================================

    pollution = pollution.rename(columns={
        "Date de début": "date",
        "code site": "station_id",
        "valeur": "value",
        "validité": "validity",
    })

    pollution["date"] = pd.to_datetime(
        pollution["date"],
        errors="coerce",
    )

    pollution["value"] = pd.to_numeric(
        pollution["value"],
        errors="coerce",
    )

    pollution["validity"] = pd.to_numeric(
        pollution["validity"],
        errors="coerce",
    )

    # ======================================
    # 6. STATION SELECTION
    # ======================================

    pollution = pollution[
        pollution["station_id"].isin(stations)
    ].copy()

    pollution = pollution.dropna(
        subset=["date", "station_id"]
    )

    # ======================================
    # 7. HANDLE REVISED MEASUREMENTS
    # ======================================

    before_revision = len(pollution)

    latest_rank = pollution.groupby(
        ["date", "station_id"]
    )["source_rank"].transform("max")

    pollution = pollution[
        pollution["source_rank"].eq(latest_rank)
    ].copy()

    revisions_removed = (
        before_revision - len(pollution)
    )

    # ======================================
    # 8. QUALITY FILTERING
    # ======================================

    before_quality = len(pollution)

    pollution = pollution[
        pollution["validity"].eq(1)
        & pollution["value"].ge(0)
    ].copy()

    pollution = pollution.dropna(
        subset=["value"]
    )

    invalid_rows_removed = (
        before_quality - len(pollution)
    )

    # ======================================
    # 9. DEDUPLICATION
    # ======================================

    before_duplicates = len(pollution)

    pollution = pollution.drop_duplicates(
        subset=[
            "date",
            "station_id",
            "value",
        ]
    )

    duplicates_removed = (
        before_duplicates - len(pollution)
    )

    pollution = (
        pollution.groupby(
            ["date", "station_id"],
            as_index=False,
        )["value"]
        .mean()
        .sort_values(["date", "station_id"])
    )

    if pollution.empty:
        raise RuntimeError(
            f"No valid measurements for {pollutant}"
        )

    pollution["pollutant"] = pollutant.upper()
    pollution["unit"] = "ug/m3"

    # ======================================
    # 10. LOAD S3 STAGING
    # ======================================

    write_csv(
        pollution,
        f"staging/pollution/{pollutant}.csv",
    )

    # ======================================
    # 11. HOURLY AGGREGATION
    # ======================================

    hourly = (
        pollution.groupby("date")
        .agg(
            value=("value", "mean"),
            station_count=("station_id", "nunique"),
        )
        .sort_index()
        .asfreq("h")
    )

    # ======================================
    # 12. DAILY AGGREGATION
    # ======================================

    daily = hourly.resample("D").agg({
        "value": "mean",
        "station_count": "mean",
    })

    daily["valid_hours"] = (
        hourly["value"]
        .resample("D")
        .count()
    )

    daily["coverage"] = (
        daily["valid_hours"] / 24
    )

    # ======================================
    # 13. COLUMN PREFIXES
    # ======================================

    hourly_datasets[pollutant] = (
        hourly.add_prefix(f"{pollutant}_")
    )

    daily_datasets[pollutant] = (
        daily.add_prefix(f"{pollutant}_")
    )

    # ======================================
    # 14. QUALITY REPORT
    # ======================================

    report["pollutants"][pollutant] = {
        "source_files": files,
        "historical_files": len(historical_files),
        "incremental_files": len(incremental_files),
        "raw_rows": raw_rows,
        "clean_rows": len(pollution),
        "revisions_removed": revisions_removed,
        "invalid_rows_removed": invalid_rows_removed,
        "duplicates_removed": duplicates_removed,
        "stations": stations,
        "observed_stations": sorted(
            pollution["station_id"].unique().tolist()
        ),
        "start_date": hourly.index.min(),
        "end_date": hourly.index.max(),
        "hourly_rows": len(hourly),
        "daily_rows": len(daily),
        "missing_hours": int(
            hourly["value"].isna().sum()
        ),
        "missing_days": int(
            daily["value"].isna().sum()
        ),
    }

    print(f"Raw rows: {raw_rows:,}")
    print(f"Clean rows: {len(pollution):,}")
    print(f"Superseded rows: {revisions_removed:,}")
    print(f"Invalid rows: {invalid_rows_removed:,}")
    print(f"Duplicates removed: {duplicates_removed:,}")
    print(f"First measurement: {hourly.index.min()}")
    print(f"Last measurement: {hourly.index.max()}")

# ==========================================
# 15. COMBINE NO2 AND PM25
# ==========================================

hourly_combined = pd.concat(
    list(hourly_datasets.values()),
    axis=1,
).sort_index().asfreq("h")

daily_combined = pd.concat(
    list(daily_datasets.values()),
    axis=1,
).sort_index().asfreq("D")

hourly_combined.index.name = "date"
daily_combined.index.name = "date"

# ==========================================
# 16. LOAD S3 CURATED
# ==========================================

write_csv(
    hourly_combined.reset_index(),
    "curated/hourly/pollution.csv",
)

write_csv(
    daily_combined.reset_index(),
    "curated/daily/pollution.csv",
)

# ==========================================
# 17. GLOBAL QUALITY REPORT
# ==========================================

report["hourly_rows"] = len(hourly_combined)
report["daily_rows"] = len(daily_combined)

report["start_date"] = hourly_combined.index.min()
report["end_date"] = hourly_combined.index.max()

write_json(
    report,
    "metadata/pollution_quality.json",
)

print("\n--- POLLUTION TRANSFORMATION SUMMARY ---")

print(f"Hourly rows: {len(hourly_combined):,}")
print(f"Daily rows: {len(daily_combined):,}")
print(f"Start date: {hourly_combined.index.min()}")
print(f"End date: {hourly_combined.index.max()}")

print("\nLatest daily measurements:")

print(daily_combined.tail(10).to_string())

print("\nPollution transformation completed.")
