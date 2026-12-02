"""RUN_MLFLOW_INTEGRATION=1 : vrais serveurs HTTP, stockage S3 simulé, UI Streamlit."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import pandas as pd
import psutil
import requests
from fastapi.testclient import TestClient

from air_quality_prediction import api_prophet as api
from air_quality_prediction.storage import S3Store
from air_quality_prediction.mvp_s3 import publish_data
from test_mvp_s3 import MemoryS3
from test_weather_mvp import fixture, forecast
from air_quality_prediction.weather import FORECAST_KEY, REGRESSORS, UNITS


def unused_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def stop_server(process):
    if process.poll() is not None:
        return
    children = psutil.Process(process.pid).children(recursive=True)
    for child in children:
        child.terminate()
    process.terminate()
    _, alive = psutil.wait_procs(children, timeout=10)
    for child in alive:
        child.kill()
    process.wait(timeout=10)


@unittest.skipUnless(os.getenv("RUN_MLFLOW_INTEGRATION") == "1", "Intégration HTTP explicite")
class ServingIntegration(unittest.TestCase):
    def test_s3_fastapi_native_serving_streamlit(self):
        import mlflow
        import mlflow.prophet
        from mlflow.models import infer_signature
        from prophet import Prophet
        from streamlit.testing.v1 import AppTest
        from air_quality_prediction.models.prophet_weather import prepare_dataset

        processes = []
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            uri = f"sqlite:///{folder}/mlflow.db"
            mlflow.set_tracking_uri(uri)
            experiment = mlflow.create_experiment("integration", artifact_location=(folder / "artifacts").as_uri())
            daily, _ = prepare_dataset(fixture())
            manifest = {}
            urls = {}
            try:
                for name, regressors in [("baseline", []), ("weather", REGRESSORS)]:
                    model = Prophet(daily_seasonality=False, uncertainty_samples=0)
                    for column in regressors:
                        model.add_regressor(column)
                    model.fit(daily[["ds", "y", *regressors]], seed=42)
                    example = daily[["ds", *regressors]].head(1).copy()
                    example["ds"] = example.ds.dt.strftime("%Y-%m-%d")
                    with mlflow.start_run(experiment_id=experiment):
                        info = mlflow.prophet.log_model(model, name="model", registered_model_name=f"prophet-no2-{name}",
                                                       signature=infer_signature(example, model.predict(example)), input_example=example)
                    version = str(info.registered_model_version)
                    model_uri = f"models:/prophet-no2-{name}/{version}"
                    with patch.object(Prophet, "fit", side_effect=AssertionError("retraining")):
                        loaded = mlflow.pyfunc.load_model(model_uri)
                        self.assertAlmostEqual(loaded.predict(example).yhat.iloc[0], model.predict(example).yhat.iloc[0])
                    metadata = {"train_end": "2021-05-14", "regressors": regressors, "weather_units": UNITS,
                                "evaluation": {"start": "2021-02-01", "end": "2021-05-14", "days": 100,
                                               "scores": {}, "limitations": "Fixture de test, aucune métrique scientifique."}}
                    manifest[name] = {"name": f"prophet-no2-{name}", "version": version, "uri": model_uri, "metadata": metadata}
                    port = unused_port()
                    urls[name] = f"http://127.0.0.1:{port}"
                    log = (folder / f"{name}.log").open("w")
                    process = subprocess.Popen([sys.executable, "-m", "mlflow", "models", "serve", "-m", model_uri,
                                                "--host", "127.0.0.1", "--port", str(port), "--workers", "1", "--env-manager", "local"],
                                               env={**os.environ, "MLFLOW_TRACKING_URI": uri, "OPENBLAS_NUM_THREADS": "1",
                                                    "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"]},
                                               stdout=log, stderr=log, start_new_session=True)
                    processes.append((process, log))
                    deadline = time.monotonic() + 60
                    while time.monotonic() < deadline:
                        try:
                            if requests.get(urls[name] + "/ping", timeout=1).ok:
                                break
                        except requests.RequestException:
                            pass
                        if process.poll() is not None:
                            self.fail((folder / f"{name}.log").read_text())
                        time.sleep(.25)
                    else:
                        self.fail("Serving non disponible après 60 secondes")

                store = S3Store(client=MemoryS3(), bucket="test")
                now = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
                history = pd.DataFrame({"no2_value": 20., "no2_valid_hours": 24},
                                       index=pd.date_range(now-pd.Timedelta(days=40), periods=40))
                publish_data(store, history, pd.DataFrame(), {"rejected_rows": 0})
                store.write_csv(forecast()[0], FORECAST_KEY)
                path = folder / "models.json"
                path.write_text(json.dumps(manifest))
                env = {"MODEL_BACKEND": "mlflow", "MODEL_MANIFEST": str(path),
                       "BASELINE_SERVING_URL": urls["baseline"], "WEATHER_SERVING_URL": urls["weather"]}
                with patch.dict(os.environ, env), patch.object(api, "get_store", return_value=store), TestClient(api.app) as client:
                    baseline = client.post("/predict?tomorrow=true")
                    weather = client.post("/predict/weather")
                    self.assertEqual(baseline.status_code, 200, baseline.text)
                    self.assertEqual(weather.status_code, 200, weather.text)
                    self.assertEqual(baseline.json()["target_date"], weather.json()["target_date"])

                    def dashboard_request(method, url, **kwargs):
                        return client.request(method, url.split("8000", 1)[-1])

                    with patch("requests.request", side_effect=dashboard_request):
                        ui = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "dashboard/prophet_app.py"), default_timeout=20).run()
                        self.assertEqual(len(ui.exception), 0)
                        self.assertEqual(len(ui.button), 1)
                    # Chaque page est rendue avec le vrai moteur Streamlit AppTest.
                    for page_index in [0, 1]:
                        class Navigation:
                            def __init__(self, pages):
                                self.pages = pages
                            def run(self):
                                self.pages[page_index]._page()
                        with patch("requests.request", side_effect=dashboard_request), patch("streamlit.navigation", side_effect=Navigation):
                            ui = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "dashboard/prophet_app.py"), default_timeout=20).run()
                            self.assertEqual(len(ui.exception), 0)
                            ui.button[0].click().run()
                            self.assertEqual(len(ui.exception), 0)
                            self.assertEqual(len(ui.error), 0)
                            self.assertEqual(len(ui.metric), 1)
                    stop_server(processes[1][0])
                    self.assertEqual(client.post("/predict/weather").status_code, 503)
                    self.assertEqual(client.post("/predict").status_code, 200)
                    self.assertEqual(client.get("/health").status_code, 200)
            finally:
                for process, log in processes:
                    stop_server(process)
                    log.close()
