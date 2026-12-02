"""API du MVP ; le modèle publié est chargé une fois au démarrage."""
import json
import logging
import time
from contextlib import asynccontextmanager
from datetime import date

from fastapi import FastAPI, HTTPException
from prophet.serialize import model_from_json

from air_quality_prediction.models.prophet_baseline import predict_next_day
from air_quality_prediction.mvp_s3 import MODEL_POINTER, load_data
from air_quality_prediction.storage import get_store
from botocore.exceptions import BotoCoreError, ClientError

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        store = get_store()
        pointer = store.read_json(MODEL_POINTER)
        app.state.model = model_from_json(store.read_bytes(pointer["model_key"]).decode())
        app.state.metadata = store.read_json(pointer["metadata_key"])
        app.state.store = store
        app.state.version = pointer["version"]
    except (OSError, ValueError, KeyError, BotoCoreError, ClientError) as exc:
        raise RuntimeError("Modèle S3 indisponible : exécuter scripts/publish_prophet.py") from exc
    yield


app = FastAPI(title="MVP Prophet NO₂", lifespan=lifespan)


def current_data():
    # Lire le pointeur une seule fois garantit un snapshot cohérent par requête.
    # Le modèle reste figé ; seules les données validées sont actualisées.
    try:
        daily, etl, version = load_data(app.state.store)
        if daily["date"].iloc[-1] < app.state.metadata["train_end"]:
            raise ValueError("Données antérieures au modèle")
        return daily, etl, version
    except (OSError, ValueError, KeyError, BotoCoreError, ClientError) as exc:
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
