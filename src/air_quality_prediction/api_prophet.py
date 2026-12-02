"""API du MVP ; le modèle publié est chargé une fois au démarrage."""
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

import pandas as pd
from fastapi import FastAPI
from prophet.serialize import model_from_json

from air_quality_prediction.models.prophet_baseline import predict_next_day

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    root = Path(os.getenv("PROPHET_PIPELINE_DIR", "artifacts/prophet_no2/pipeline"))
    try:
        pointer = json.loads((root / "latest.json").read_text())
        run_dir = root / pointer["run_dir"]
        app.state.model = model_from_json((run_dir / "model/model.json").read_text())
        app.state.metadata = json.loads((run_dir / "model/metadata.json").read_text())
        app.state.etl = json.loads((run_dir / "etl.json").read_text())
        daily = pd.read_csv(run_dir / "daily.csv")
        app.state.history = daily.tail(60).to_dict(orient="records")
        app.state.version = run_dir.name
    except (OSError, ValueError, KeyError) as exc:
        raise RuntimeError("Modèle indisponible : exécuter python -m air_quality_prediction.pipeline_prophet") from exc
    yield


app = FastAPI(title="MVP Prophet NO₂", lifespan=lifespan)


@app.get("/health")
def health():
    last = app.state.metadata["train_end"]
    return {"status": "ok", "model_version": app.state.version, "last_observation": last,
            "data_age_days": (date.today() - date.fromisoformat(last)).days}


@app.get("/history")
def history():
    return {"observations": app.state.history, "metadata": app.state.metadata, "etl": app.state.etl}


@app.post("/predict")
def predict():
    start = time.perf_counter()
    result = predict_next_day(app.state.model)
    result.update({"model_version": app.state.version, "latency_ms": round((time.perf_counter() - start) * 1000, 2)})
    logger.info("prediction %s", json.dumps(result))
    return result
