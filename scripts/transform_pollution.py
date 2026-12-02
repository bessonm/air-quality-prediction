"""Transforme les exports S3 ; --no2-only publie le dataset du MVP."""
import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from air_quality_prediction.pollution import COLUMNS, STATIONS, transform_pollution
from air_quality_prediction.storage import get_store


def run(no2_only=False, store=None):
    store = store or get_store()
    all_files = store.list_files("raw/geodair/")
    hourly_datasets, daily_datasets = [], []
    report = {"execution_date": datetime.now(timezone.utc).isoformat(), "pollutants": {}}
    for pollutant in (["no2"] if no2_only else STATIONS):
        historical = [k for k in all_files if "/incremental/" not in k and Path(k).name.startswith(f"{pollutant}_") and k.endswith(".csv")]
        incremental = [k for k in all_files if "/incremental/" in k and Path(k).name == f"{pollutant}.csv"]
        files = sorted(historical) + sorted(incremental)
        if not files:
            raise ValueError(f"No raw data for {pollutant}; upload historical data first")
        frames = [store.read_csv(k, sep=";", usecols=COLUMNS) for k in files]
        clean, hourly, daily, rejected, quality = transform_pollution(frames, pollutant)
        quality.update(source_files=files, historical_files=len(historical), incremental_files=len(incremental))
        report["pollutants"][pollutant] = quality
        if no2_only:
            from air_quality_prediction.mvp_s3 import publish_data
            return publish_data(store, daily, rejected, quality)
        store.write_csv(clean, f"staging/pollution/{pollutant}.csv")
        hourly_datasets.append(hourly)
        daily_datasets.append(daily)
    hourly = pd.concat(hourly_datasets, axis=1).sort_index().asfreq("h")
    daily = pd.concat(daily_datasets, axis=1).sort_index().asfreq("D")
    store.write_csv(hourly.rename_axis("date").reset_index(), "curated/hourly/pollution.csv")
    store.write_csv(daily.rename_axis("date").reset_index(), "curated/daily/pollution.csv")
    report.update(hourly_rows=len(hourly), daily_rows=len(daily), start_date=str(hourly.index.min()), end_date=str(hourly.index.max()))
    store.write_json(report, "metadata/pollution_quality.json")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no2-only", action="store_true")
    args = parser.parse_args()
    print(run(args.no2_only))
