"""API du MVP ; le modèle publié est chargé une fois au démarrage."""
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException
from prophet.serialize import model_from_json

from air_quality_prediction.models.prophet_baseline import predict_next_day, prepare_daily
from air_quality_prediction.pipeline_prophet import active_data_dir

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    root = Path(os.getenv("PROPHET_PIPELINE_DIR", "artifacts/prophet_no2/pipeline"))
    try:
        pointer = json.loads((root / "latest.json").read_text())
        run_dir = root / pointer["run_dir"]
        app.state.model = model_from_json((run_dir / "model/model.json").read_text())
        app.state.metadata = json.loads((run_dir / "model/metadata.json").read_text())
        app.state.root = root
        app.state.version = run_dir.name
    except (OSError, ValueError, KeyError) as exc:
        raise RuntimeError("Modèle indisponible : exécuter python -m air_quality_prediction.pipeline_prophet") from exc
    yield


app = FastAPI(title="MVP Prophet NO₂", lifespan=lifespan)


def current_data():
    # Lire le pointeur une seule fois garantit un snapshot cohérent par requête.
    # Le modèle reste figé ; seules les données validées sont actualisées.
    try:
        directory = active_data_dir(app.state.root)
        daily = pd.read_csv(directory / "daily.csv")
        prepare_daily(daily)
        if daily["date"].iloc[-1] < app.state.metadata["train_end"]:
            raise ValueError("Données antérieures au modèle")
        return daily, json.loads((directory / "etl.json").read_text()), directory.name
    except (OSError, ValueError, KeyError) as exc:
        logger.error("Données publiées indisponibles : %s", exc)
        raise HTTPException(503, "Données publiées indisponibles") from exc


@app.get("/health")
def health():
    daily, etl, version = current_data()
    last = str(daily["date"].iloc[-1])
    return {"status": "ok", "model_version": app.state.version, "data_version": version,
            "training_end": app.state.metadata["train_end"], "last_observation": last,
            "data_age_days": (date.today() - date.fromisoformat(last)).days}


@app.get("/history")
def history():
    daily, etl, version = current_data()
    return {"observations": daily.tail(60).to_dict(orient="records"), "metadata": app.state.metadata, "etl": etl, "data_version": version}


@app.post("/predict")
def predict():
    start = time.perf_counter()
    daily, etl, version = current_data()
    result = predict_next_day(app.state.model, str(daily["date"].iloc[-1]))
    result["data_version"] = version
    result.update({"model_version": app.state.version, "latency_ms": round((time.perf_counter() - start) * 1000, 2)})
    logger.info("prediction %s", json.dumps(result))
    return result
