
import sys
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from air_quality_prediction.storage import (
    read_csv,
    write_json,
)

# ==========================================
# 1. CONFIGURATION
# ==========================================

NOW = pd.Timestamp(datetime.now(timezone.utc))

TARGETS = [
    "no2_value",
    "pm25_value",
]

WEATHER_FEATURES = [
    "temperature_mean",
    "temperature_min",
    "temperature_max",
    "humidity_mean",
    "precipitation_sum",
    "wind_speed_mean",
    "wind_speed_max",
    "sea_level_pressure_mean",
    "wind_direction_sin_mean",
    "wind_direction_cos_mean",
]

report = {
    "execution_date": NOW.isoformat(),
    "checks": [],
    "datasets": {},
}


# ==========================================
# 2. VALIDATION HELPER
# ==========================================

def check(name, condition, details="", critical=True):

    status = (
        "PASS" if condition
        else "FAIL" if critical
        else "WARNING"
    )

    report["checks"].append({
        "name": name,
        "status": status,
        "details": str(details),
    })

    print(f"[{status}] {name} | {details}")


# ==========================================
# 3. LOAD DATASETS
# ==========================================

hourly = read_csv(
    "curated/hourly/air_quality.csv"
)

daily = read_csv(
    "curated/daily/air_quality.csv"
)

forecast = read_csv(
    "staging/weather_forecast/latest_daily.csv"
)

datasets = {
    "hourly": hourly,
    "daily": daily,
    "forecast": forecast,
}

# ==========================================
# 4. STRUCTURAL VALIDATION
# ==========================================

for name, df in datasets.items():

    print(f"\n--- {name.upper()} ---")

    df["date"] = pd.to_datetime(
        df["date"],
        utc=True,
        errors="coerce",
    )

    check(
        f"{name}: non-empty",
        not df.empty,
        f"{len(df):,} rows",
    )

    check(
        f"{name}: valid dates",
        not df["date"].isna().any(),
    )

    check(
        f"{name}: unique dates",
        not df["date"].duplicated().any(),
    )

    check(
        f"{name}: chronological order",
        df["date"].is_monotonic_increasing,
    )

    frequency = "h" if name == "hourly" else "D"

    expected_dates = pd.date_range(
        start=df["date"].min(),
        end=df["date"].max(),
        freq=frequency,
    )

    missing_dates = expected_dates.difference(
        pd.DatetimeIndex(df["date"])
    )

    check(
        f"{name}: temporal continuity",
        len(missing_dates) == 0,
        f"{len(missing_dates)} missing timestamps",
    )

    report["datasets"][name] = {
        "rows": len(df),
        "columns": len(df.columns),
        "start_date": df["date"].min(),
        "end_date": df["date"].max(),
        "coverage": {
            column: float(df[column].notna().mean())
            for column in df.columns
        },
    }

# ==========================================
# 5. POLLUTION VALIDATION
# ==========================================

print("\n--- POLLUTION QUALITY ---")

for column in TARGETS:

    values = daily[column].dropna()

    coverage = daily[column].notna().mean()

    check(
        f"{column}: non-negative values",
        not values.empty
        and np.isfinite(values).all()
        and values.ge(0).all(),
    )

    check(
        f"{column}: historical coverage",
        coverage >= 0.95,
        f"{coverage:.2%}",
        critical=False,
    )

    latest_date = daily.loc[
        daily[column].notna(),
        "date",
    ].max()

    age = (
        NOW.normalize() - latest_date
    ).days

    check(
        f"{column}: freshness",
        0 <= age <= 2,
        f"Latest valid day: {latest_date}",
        critical=False,
    )

# ==========================================
# 6. WEATHER VALIDATION
# ==========================================

print("\n--- WEATHER QUALITY ---")

for column in WEATHER_FEATURES:

    coverage = daily[column].notna().mean()

    check(
        f"{column}: historical coverage",
        coverage >= 0.95,
        f"{coverage:.2%}",
        critical=False,
    )

check(
    "Humidity physical range",
    daily["humidity_mean"]
    .dropna()
    .between(0, 100)
    .all(),
)

check(
    "Precipitation physical range",
    daily["precipitation_sum"]
    .dropna()
    .ge(0)
    .all(),
)

check(
    "Wind speed physical range",
    daily["wind_speed_mean"]
    .dropna()
    .ge(0)
    .all(),
)

# ==========================================
# 7. FORECAST VALIDATION
# ==========================================

print("\n--- FORECAST QUALITY ---")

check(
    "Forecast: seven days",
    len(forecast) == 7,
    f"{len(forecast)} days",
)

expected_forecast_dates = pd.date_range(
    start=NOW.normalize() + pd.Timedelta(days=1),
    periods=7,
    freq="D",
)

check(
    "Forecast: J+1 to J+7",
    pd.DatetimeIndex(forecast["date"]).equals(
        expected_forecast_dates
    ),
)

check(
    "Forecast: unique acquisition",
    forecast["forecast_run_id"].nunique() == 1,
)

retrieved = pd.to_datetime(
    forecast["retrieved_at"],
    utc=True,
    errors="coerce",
)

forecast_age = NOW - retrieved.max()

check(
    "Forecast: recent acquisition",
    pd.Timedelta(0)
    <= forecast_age
    <= pd.Timedelta(hours=24),
    str(forecast_age),
)

for column in WEATHER_FEATURES:

    check(
        f"Forecast: {column}",
        forecast[column].notna().all()
        and np.isfinite(forecast[column]).all(),
    )

# ==========================================
# 8. HISTORICAL ALIGNMENT
# ==========================================

print("\n--- DATASET ALIGNMENT ---")

latest_weather = daily.loc[
    daily["temperature_mean"].notna(),
    "date",
].max()

latest_pollution = daily.loc[
    daily[TARGETS].notna().all(axis=1),
    "date",
].max()

weather_delay = (
    latest_pollution - latest_weather
).days

check(
    "Weather / pollution alignment",
    weather_delay <= 2,
    f"Weather delay: {weather_delay} days",
    critical=False,
)

# ==========================================
# 9. FINAL REPORT
# ==========================================

passed = sum(
    c["status"] == "PASS"
    for c in report["checks"]
)

warnings = sum(
    c["status"] == "WARNING"
    for c in report["checks"]
)

failed = sum(
    c["status"] == "FAIL"
    for c in report["checks"]
)

report["summary"] = {
    "passed": passed,
    "warnings": warnings,
    "failed": failed,
    "total": len(report["checks"]),
}

report["status"] = (
    "FAILED" if failed
    else "WARNING" if warnings
    else "SUCCESS"
)

run_id = NOW.strftime("%Y%m%dT%H%M%S%fZ")

write_json(
    report,
    f"metadata/data_quality/{run_id}.json",
)

write_json(
    report,
    "metadata/data_quality_latest.json",
)

print("\n--- DATA QUALITY SUMMARY ---")
print(f"Passed: {passed}")
print(f"Warnings: {warnings}")
print(f"Failed: {failed}")
print(f"Global status: {report['status']}")

if failed:
    sys.exit(1)

sys.exit(0)
