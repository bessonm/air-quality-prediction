
import sys
from pathlib import Path
from datetime import datetime, timezone

import requests
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from air_quality_prediction.storage import (
    write_csv,
    write_json,
)

# ==========================================
# 1. CONFIGURATION
# ==========================================

LATITUDE = 48.821667
LONGITUDE = 2.337833

API_URL = "https://api.open-meteo.com/v1/forecast"

VARIABLES = {
    "temperature_2m": "temperature",
    "relative_humidity_2m": "humidity",
    "dew_point_2m": "dew_point",
    "precipitation": "precipitation",
    "wind_speed_10m": "wind_speed",
    "wind_direction_10m": "wind_direction",
    "surface_pressure": "station_pressure",
    "pressure_msl": "sea_level_pressure",
}

params = {
    "latitude": LATITUDE,
    "longitude": LONGITUDE,
    "hourly": ",".join(VARIABLES),
    "timezone": "UTC",
    "wind_speed_unit": "ms",
    "temperature_unit": "celsius",
    "precipitation_unit": "mm",
    "forecast_days": 8,
}

# ==========================================
# 2. EXTRACT - OPEN-METEO API
# ==========================================

print("[API] Requesting Open-Meteo forecasts")

response = requests.get(
    API_URL,
    params=params,
    timeout=60,
)

response.raise_for_status()

payload = response.json()

expected_units = {"temperature_2m": "°C", "relative_humidity_2m": "%",
                  "wind_speed_10m": "m/s", "precipitation": "mm", "pressure_msl": "hPa"}
if payload.get("utc_offset_seconds") != 0:
    raise ValueError("Open-Meteo doit fournir des journées UTC")
for variable, unit in expected_units.items():
    if payload.get("hourly_units", {}).get(variable) != unit:
        raise ValueError(f"Unité Open-Meteo incompatible : {variable}, attendu {unit}")

retrieved_at = datetime.now(timezone.utc)

run_id = retrieved_at.strftime(
    "%Y%m%dT%H%M%S%fZ"
)

print(f"[OK] HTTP {response.status_code}")
print(f"Retrieval time: {retrieved_at}")
print(f"API latitude: {payload['latitude']}")
print(f"API longitude: {payload['longitude']}")

# ==========================================
# 3. LOAD - S3 RAW
# ==========================================

raw_key = (
    f"raw/openmeteo/{run_id}.json"
)

write_json(payload, raw_key)

# ==========================================
# 4. TRANSFORMATION
# ==========================================

hourly = pd.DataFrame(payload["hourly"])

hourly = hourly.rename(
    columns={
        "time": "date",
        **VARIABLES,
    }
)

hourly["date"] = pd.to_datetime(
    hourly["date"],
    utc=True,
    errors="raise",
)

hourly = hourly.sort_values("date")

if hourly["date"].duplicated().any():
    raise ValueError("Duplicate forecast dates")

for column in VARIABLES.values():

    hourly[column] = pd.to_numeric(
        hourly[column],
        errors="coerce",
    )

angle = np.deg2rad(hourly["wind_direction"])

hourly["wind_direction_sin"] = np.sin(angle)
hourly["wind_direction_cos"] = np.cos(angle)

hourly.loc[
    hourly["wind_speed"].eq(0),
    ["wind_direction_sin", "wind_direction_cos"]
] = np.nan

# ==========================================
# 5. SELECT J+1 TO J+7
# ==========================================

tomorrow = (
    pd.Timestamp(retrieved_at).normalize()
    + pd.Timedelta(days=1)
)

end_date = tomorrow + pd.Timedelta(days=7)

hourly = hourly[
    (hourly["date"] >= tomorrow)
    & (hourly["date"] < end_date)
].copy()

if len(hourly) != 168:
    raise ValueError(
        f"Expected 168 hours, got {len(hourly)}"
    )

hourly = hourly.set_index("date")

# ==========================================
# 6. DAILY AGGREGATION
# ==========================================

daily = hourly.resample("D").agg({
    "temperature": ["mean", "min", "max"],
    "humidity": ["mean", "min", "max"],
    "dew_point": "mean",
    "precipitation": "sum",
    "wind_speed": ["mean", "max"],
    "station_pressure": "mean",
    "sea_level_pressure": "mean",
    "wind_direction_sin": "mean",
    "wind_direction_cos": "mean",
})

daily.columns = [
    "_".join(column)
    for column in daily.columns
]

daily["precipitation_sum"] = (
    hourly["precipitation"]
    .resample("D")
    .sum(min_count=24)
)

daily["wind_direction_mean"] = (
    np.degrees(
        np.arctan2(
            daily["wind_direction_sin_mean"],
            daily["wind_direction_cos_mean"],
        )
    ) + 360
) % 360

for column in hourly.columns:

    daily[f"{column}_coverage"] = (
        hourly[column]
        .resample("D")
        .count() / 24
    )

# ==========================================
# 7. FORECAST METADATA
# ==========================================

hourly = hourly.reset_index()
daily = daily.reset_index()

for df in [hourly, daily]:

    df["retrieved_at"] = retrieved_at.isoformat()
    df["forecast_run_id"] = run_id

    df["forecast_horizon_days"] = (
        df["date"].dt.normalize()
        - pd.Timestamp(retrieved_at).normalize()
    ).dt.days

if len(daily) != 7:
    raise ValueError("Expected 7 forecast days")

# ==========================================
# 8. LOAD - S3 STAGING
# ==========================================

write_csv(
    hourly,
    f"staging/weather_forecast/{run_id}/hourly.csv",
)

write_csv(
    daily,
    f"staging/weather_forecast/{run_id}/daily.csv",
)

write_csv(
    hourly,
    "staging/weather_forecast/latest_hourly.csv",
)

write_csv(
    daily,
    "staging/weather_forecast/latest_daily.csv",
)

# ==========================================
# 9. QUALITY REPORT
# ==========================================

report = {
    "retrieved_at": retrieved_at.isoformat(),
    "forecast_run_id": run_id,
    "source": "Open-Meteo",
    "reference_station": "75114001",
    "requested_latitude": LATITUDE,
    "requested_longitude": LONGITUDE,
    "returned_latitude": payload["latitude"],
    "returned_longitude": payload["longitude"],
    "hourly_units": payload.get("hourly_units"),
    "hourly_rows": len(hourly),
    "daily_rows": len(daily),
    "start_date": daily["date"].min(),
    "end_date": daily["date"].max(),
    "column_coverage": {
        column: float(daily[column].notna().mean())
        for column in daily.columns
    },
    "raw_key": raw_key,
}

write_json(
    report,
    "metadata/openmeteo_quality.json",
)

print("\n--- OPEN-METEO FORECAST ---")

print(
    daily[
        [
            "date",
            "forecast_horizon_days",
            "temperature_mean",
            "humidity_mean",
            "precipitation_sum",
            "wind_speed_mean",
        ]
    ].to_string(index=False)
)

print(f"\nHourly rows: {len(hourly)}")
print(f"Daily rows: {len(daily)}")
print("Open-Meteo ingestion completed.")
