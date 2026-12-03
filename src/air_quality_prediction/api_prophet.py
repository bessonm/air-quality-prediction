"""API du MVP ; le modèle publié est chargé une fois au démarrage."""
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone

import math
from pathlib import Path
import pandas as pd
import requests

from fastapi import FastAPI, HTTPException
from prophet.serialize import model_from_json

from air_quality_prediction.models.prophet_baseline import predict_next_day
from air_quality_prediction.mvp_s3 import MODEL_POINTER, load_data
from air_quality_prediction.storage import get_store
from botocore.exceptions import BotoCoreError, ClientError
from air_quality_prediction.weather import FORECAST_KEY, forecast_input

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        store = get_store()
        app.state.store = store
        app.state.serving = os.getenv("MODEL_BACKEND", "legacy") == "mlflow"
        if app.state.serving:
            app.state.models = json.loads(Path(os.environ["MODEL_MANIFEST"]).read_text())
            baseline = model_config("baseline")
            app.state.metadata = baseline["metadata"]
            app.state.version = baseline["version"]
        else:
            pointer = store.read_json(MODEL_POINTER)
            app.state.model = model_from_json(store.read_bytes(pointer["model_key"]).decode())
            app.state.metadata = store.read_json(pointer["metadata_key"])
            app.state.version = pointer["version"]
    except (OSError, ValueError, KeyError, BotoCoreError, ClientError) as exc:
        raise RuntimeError("Modèle S3 indisponible : exécuter scripts/publish_prophet.py") from exc
    yield


app = FastAPI(title="MVP Prophet NO₂", lifespan=lifespan)


def model_config(name):
    config = app.state.models[name]
    if config["uri"] != f"models:/prophet-no2-{name}/{int(config['version'])}":
        raise ValueError("Version MLflow incohérente")
    return config


def invoke(name, row):
    url = os.environ.get(f"{name.upper()}_SERVING_URL", f"http://serving-{name}:5001")
    response = requests.post(url.rstrip("/") + "/invocations",
                             json={"dataframe_records": [row]}, timeout=20)
    response.raise_for_status()
    value = float(response.json()["predictions"][0]["yhat"])
    if not math.isfinite(value):
        raise ValueError("Prédiction non finie")
    return value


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
    if app.state.serving:
        try:
            url = os.environ.get("BASELINE_SERVING_URL", "http://serving-baseline:5001")
            requests.get(url.rstrip("/") + "/ping", timeout=3).raise_for_status()
        except requests.RequestException as exc:
            raise HTTPException(503, "Serving sans météo indisponible") from exc
    return {"status": "ok", "model_version": app.state.version, "data_version": version,
            "training_end": app.state.metadata["train_end"], "last_observation": last,
            "data_age_days": (date.today() - date.fromisoformat(last)).days}


@app.get("/history")
def history():
    daily, etl, version = current_data()
    return {"observations": daily.tail(60).to_dict(orient="records"), "metadata": app.state.metadata, "etl": etl, "data_version": version,
            "models": app.state.models if app.state.serving else {}}


@app.post("/predict")
def predict(tomorrow: bool = False):
    start = time.perf_counter()
    daily, etl, version = current_data()
    last = str(daily["date"].iloc[-1])
    origin = datetime.now(timezone.utc).date()
    target = (origin if tomorrow else date.fromisoformat(last)) + timedelta(days=1)
    try:
        if app.state.serving:
            value = invoke("baseline", {"ds": target.isoformat()})
        elif tomorrow:
            value = float(app.state.model.predict(pd.DataFrame({"ds": [pd.Timestamp(target)]}))["yhat"].iloc[0])
        else:
            value = predict_next_day(app.state.model, last)["prediction"]
        if not math.isfinite(value):
            raise ValueError("Prédiction non finie")
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as exc:
        raise HTTPException(503, "Modèle sans météo indisponible") from exc
    result = {"model_name": "prophet-no2-baseline", "pollutant": "NO2", "unit": "µg/m³",
              "prediction": value, "target_date": target.isoformat(), "last_observation": last,
              "forecast_origin": origin.isoformat(), "timezone": "UTC",
              "horizon_from_last_observation_days": (target - date.fromisoformat(last)).days,
              "training_end": app.state.metadata["train_end"]}
    result["data_version"] = version
    result.update({"model_version": app.state.version, "latency_ms": round((time.perf_counter() - start) * 1000, 2)})
    logger.info("prediction %s", json.dumps(result))
    return result


@app.post("/predict/weather")
def predict_weather():
    start = time.perf_counter()
    if not app.state.serving:
        raise HTTPException(503, "Modèle météo non configuré")
    daily, _, version = current_data()
    now = datetime.now(timezone.utc)
    target = now.date() + timedelta(days=1)
    try:
        config = model_config("weather")
        if target <= date.fromisoformat(config["metadata"]["train_end"]):
            raise ValueError("Date cible antérieure à la fin de l'entraînement météo")
        row, retrieved = forecast_input(app.state.store.read_csv(FORECAST_KEY), target, now,
                                        config["metadata"]["regressors"])
        value = invoke("weather", row)
    except (OSError, requests.RequestException, ValueError, KeyError, IndexError, TypeError, BotoCoreError, ClientError) as exc:
        logger.error("Prévision météo indisponible : %s", exc)
        raise HTTPException(503, f"Prévision météo indisponible : {exc}") from exc
    last = str(daily["date"].iloc[-1])
    result = {"model_name": config["name"], "model_version": config["version"],
              "prediction": value, "pollutant": "NO2", "unit": "µg/m³", "target_date": target.isoformat(),
              "forecast_origin": now.date().isoformat(), "timezone": "UTC", "last_observation": last,
              "horizon_from_last_observation_days": (target - date.fromisoformat(last)).days,
              "training_end": config["metadata"]["train_end"], "weather_retrieved_at": retrieved,
              "weather_variables": {k: v for k, v in row.items() if k != "ds"},
              "weather_units": config["metadata"]["weather_units"], "data_version": version,
              "latency_ms": round((time.perf_counter() - start) * 1000, 2)}
    logger.info("prediction %s", json.dumps(result))
    return result
