"""Publication atomique des données du MVP, modèle publié séparément."""
import hashlib
from datetime import datetime, timezone

import pandas as pd

from air_quality_prediction.models.prophet_baseline import prepare_daily

DATA_POINTER = "curated/prophet_no2/latest.json"
MODEL_POINTER = "artifacts/prophet_no2/latest.json"


def publish_data(store, daily, rejected, quality):
    frame = daily.rename(columns={"no2_value": "concentration", "no2_valid_hours": "valid_hours"})
    frame = frame[["concentration", "valid_hours"]].rename_axis("date").reset_index()
    today = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    frame = frame.loc[frame["date"] < today].reset_index(drop=True)
    prepare_daily(frame)
    body = frame.to_csv(index=False).encode()
    digest = hashlib.sha256(body).hexdigest()
    last = frame["date"].iloc[-1].date().isoformat()
    old = store.optional_json(DATA_POINTER)
    if old and last < old["last_observation"]:
        raise ValueError("La dernière observation reculerait ; publication annulée")
    if old and old["sha256"] == digest:
        return {"status": "unchanged", **old}
    version = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    prefix = f"curated/prophet_no2/{version}"
    report = {**quality, "daily_rows": len(frame), "last_observation": last, "run_id": version}
    store.write_bytes(f"{prefix}/daily.csv", body, "text/csv")
    store.write_csv(rejected, f"{prefix}/rejected.csv")
    store.write_json(report, f"{prefix}/etl.json")
    pointer = {"version": version, "daily_key": f"{prefix}/daily.csv", "etl_key": f"{prefix}/etl.json",
               "last_observation": last, "sha256": digest}
    # Aucun lecteur ne voit les fichiers partiellement publiés.
    store.write_json(pointer, DATA_POINTER)
    return {"status": "updated", **pointer}


def load_data(store):
    pointer = store.read_json(DATA_POINTER)
    daily = store.read_csv(pointer["daily_key"])
    prepare_daily(daily)
    return daily, store.read_json(pointer["etl_key"]), pointer["version"]
