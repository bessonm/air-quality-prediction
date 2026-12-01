
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from air_quality_prediction.storage import (
    list_files,
    read_csv,
)

files = [
    key for key in list_files("raw/meteofrance/")
    if key.lower().endswith(".csv.gz")
]

if not files:
    raise RuntimeError("No weather files found")

print("\n--- WEATHER FILES ---")

for key in files:
    print(key)

frames = []

for key in files:
    print(f"\n[READ] {key}")

    df = read_csv(
        key,
        sep=";",
        low_memory=False,
        dtype={
            "NUM_POSTE": "string",
            "AAAAMMJJHH": "string",
        },
    )

    frames.append(df)

weather = pd.concat(frames, ignore_index=True)

weather["date_utc"] = pd.to_datetime(
    weather["AAAAMMJJHH"],
    format="%Y%m%d%H",
    utc=True,
    errors="coerce",
)

print("\n--- GENERAL INFORMATION ---")
print("Rows:", len(weather))
print("Columns:", len(weather.columns))
print("Start:", weather["date_utc"].min())
print("End:", weather["date_utc"].max())

print("\n--- STATIONS ---")

stations = weather.groupby("NUM_POSTE").agg(
    name=("NOM_USUEL", "first"),
    latitude=("LAT", "first"),
    longitude=("LON", "first"),
    rows=("date_utc", "size"),
    start=("date_utc", "min"),
    end=("date_utc", "max"),
)

print(stations.to_string())

print("\n--- WEATHER VARIABLES ---")

variables = {
    "T": "Temperature",
    "TD": "Dew point",
    "U": "Humidity",
    "RR1": "Precipitation",
    "FF": "Wind speed",
    "DD": "Wind direction",
    "PSTAT": "Station pressure",
    "PMER": "Sea level pressure",
    "GLO": "Global radiation",
    "INS": "Sunshine duration",
}

for column, description in variables.items():

    if column not in weather.columns:
        print(f"{column:8} {description:25} ABSENT")
        continue

    values = pd.to_numeric(
        weather[column],
        errors="coerce",
    )

    print(
        f"{column:8} "
        f"{description:25} "
        f"Coverage: {values.notna().mean():.2%} "
        f"Min: {values.min():.2f} "
        f"Max: {values.max():.2f}"
    )

print("\n--- ALL AVAILABLE COLUMNS ---")
print(weather.columns.tolist())

print("\nWeather inspection completed.")
