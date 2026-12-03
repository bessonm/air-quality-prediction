
import sys
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from air_quality_prediction.storage import (
    read_csv,
    write_csv,
    write_json,
)

# Geod'air UTC assumption - must be confirmed
POLLUTION_TIMEZONE = "UTC"

report = {
    "execution_date": datetime.now(
        timezone.utc
    ).isoformat(),
    "reference_weather_station": "75114001",
    "pollution_timezone": POLLUTION_TIMEZONE,
    "pollution_timezone_verified": False,
    "datasets": {},
}


def merge_dataset(frequency):

    print(f"\n--- {frequency.upper()} ---")

    # ======================================
    # 1. EXTRACT
    # ======================================

    pollution = read_csv(
        f"curated/{frequency}/pollution.csv"
    )

    weather = read_csv(
        f"curated/{frequency}/weather.csv"
    )

    print(f"Pollution rows: {len(pollution):,}")
    print(f"Weather rows: {len(weather):,}")

    # ======================================
    # 2. TIME NORMALIZATION
    # ======================================

    pollution["date"] = pd.to_datetime(
        pollution["date"],
        errors="raise",
    )

    if pollution["date"].dt.tz is None:

        pollution["date"] = (
            pollution["date"]
            .dt.tz_localize(POLLUTION_TIMEZONE)
            .dt.tz_convert("UTC")
        )

    else:

        pollution["date"] = (
            pollution["date"]
            .dt.tz_convert("UTC")
        )

    weather["date"] = pd.to_datetime(
        weather["date"],
        utc=True,
        errors="raise",
    )

    # ======================================
    # 3. DATA QUALITY
    # ======================================

    for name, df in [
        ("pollution", pollution),
        ("weather", weather),
    ]:

        if df["date"].isna().any():
            raise ValueError(
                f"Missing dates in {name}"
            )

        if df["date"].duplicated().any():
            raise ValueError(
                f"Duplicate dates in {name}"
            )

    # ======================================
    # 4. MERGE
    # ======================================

    merged = pollution.merge(
        weather,
        on="date",
        how="left",
        validate="one_to_one",
        indicator=True,
    )

    matched_rows = int(
        merged["_merge"].eq("both").sum()
    )

    unmatched_rows = int(
        merged["_merge"].eq("left_only").sum()
    )

    merged["weather_available"] = (
        merged["_merge"].eq("both")
    )

    merged = (
        merged
        .drop(columns="_merge")
        .sort_values("date")
        .reset_index(drop=True)
    )

    assert len(merged) == len(pollution)

    # ======================================
    # 5. COVERAGE REPORT
    # ======================================

    coverage = {
        column: float(
            merged[column].notna().mean()
        )
        for column in merged.columns
        if column != "date"
    }

    print(f"Matched rows: {matched_rows:,}")
    print(f"Unmatched rows: {unmatched_rows:,}")

    print(
        f"Temporal match rate: "
        f"{matched_rows / len(merged):.2%}"
    )

    print("\n--- COLUMN COVERAGE ---")

    for column, value in coverage.items():
        print(f"{column}: {value:.2%}")

    # ======================================
    # 6. LOAD - S3 CURATED
    # ======================================

    output_key = (
        f"curated/{frequency}/air_quality.csv"
    )

    write_csv(merged, output_key)

    report["datasets"][frequency] = {
        "pollution_rows": len(pollution),
        "weather_rows": len(weather),
        "merged_rows": len(merged),
        "matched_rows": matched_rows,
        "unmatched_rows": unmatched_rows,
        "match_rate": matched_rows / len(merged),
        "start_date": merged["date"].min(),
        "end_date": merged["date"].max(),
        "columns": list(merged.columns),
        "column_coverage": coverage,
        "output_key": output_key,
    }

    return merged


# ==========================================
# 7. EXECUTION
# ==========================================

hourly = merge_dataset("hourly")
daily = merge_dataset("daily")

write_json(
    report,
    "metadata/merge_quality.json",
)

print("\n--- MERGE SUMMARY ---")
print(f"Hourly rows: {len(hourly):,}")
print(f"Daily rows: {len(daily):,}")
print(f"Daily columns: {len(daily.columns)}")

print("\nDaily dataset preview:")
print(daily.tail())

print("\nMerge completed.")
