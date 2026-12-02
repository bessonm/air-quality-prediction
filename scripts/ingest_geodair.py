"""Ingestion Geod'air vers S3 ; --no2-only reprend depuis les données du MVP."""
import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from air_quality_prediction.geodair import GeodairClient
from air_quality_prediction.storage import get_store


def run(no2_only=False, store=None, client=None):
    store = store or get_store()
    end = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    start = end - timedelta(days=7)
    if no2_only:
        from air_quality_prediction.mvp_s3 import DATA_POINTER
        current = store.optional_json(DATA_POINTER)
        if not current:
            raise ValueError("Initialiser S3 avec run_pipeline.py --no2-only --skip-ingestion avant l'ingestion")
        start = pd.Timestamp(current["last_observation"], tz="UTC").to_pydatetime() - timedelta(days=6)
    if start >= end:
        raise ValueError("Période d'ingestion invalide")
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report = {"run_id": run_id, "start_date": start.isoformat(), "end_date": end.isoformat(), "pollutants": {}}
    owned = client is None
    if owned:
        client = GeodairClient(env_path=ROOT / ".env", min_request_interval=15, poll_interval=15)
    try:
        with TemporaryDirectory() as directory:
            for pollutant, code in ({"no2": "03"} if no2_only else {"no2": "03", "pm25": "39"}).items():
                print(f"[INGEST] {pollutant}: {start.isoformat()} -> {end.isoformat()}", flush=True)
                path = client.download_measurements_chunked_csv(
                    date_debut=start.strftime("%d/%m/%Y %H:%M"), date_fin=end.strftime("%d/%m/%Y %H:%M"),
                    type_donnee="a1", polluant=code, departement="75", chunk_days=7,
                    directory=directory, filename=f"{pollutant}.csv")
                df = pd.read_csv(path, sep=";", low_memory=False)
                required = {"Date de début", "code site", "valeur", "validité"}
                if df.empty or not required.issubset(df.columns):
                    raise ValueError(f"Export {pollutant} vide ou incomplet")
                dates = pd.to_datetime(df["Date de début"], errors="coerce", utc=True)
                if dates.isna().any() or (dates < start).any() or (dates > end).any():
                    raise ValueError("Dates invalides ou hors période")
                if no2_only and ("Polluant" not in df or not df["Polluant"].eq("NO2").all()):
                    raise ValueError("Polluant inattendu")
                key = f"raw/geodair/incremental/{run_id}/{pollutant}.csv"
                store.write_bytes(key, path.read_bytes(), "text/csv")
                report["pollutants"][pollutant] = {"rows": len(df), "raw_key": key}
    finally:
        if owned:
            client.close()
    report["status"] = "success"
    store.write_json(report, f"metadata/geodair/{run_id}.json")
    store.write_json(report, "metadata/geodair_no2_latest.json" if no2_only else "metadata/geodair_latest.json")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no2-only", action="store_true")
    args = parser.parse_args()
    print(run(args.no2_only))
