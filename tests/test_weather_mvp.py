import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from air_quality_prediction import api_prophet as api
from air_quality_prediction.models.prophet_weather import prepare_dataset, temporal_split, train_evaluate
from air_quality_prediction.weather import REGRESSORS, UNITS, forecast_input
from test_mvp_s3 import MemoryS3, script
from air_quality_prediction.storage import S3Store
from air_quality_prediction.mvp_s3 import load_data, DATA_POINTER


def fixture(days=500):
    frame = pd.DataFrame({"date": pd.date_range("2020-01-01", periods=days), "no2_value": np.arange(days) % 25 + 10.})
    for column, value in zip(REGRESSORS, [15., 70., 3., 1., 1015.]):
        frame[column] = value
        frame[column.rsplit("_", 1)[0] + "_coverage"] = 1.
    return frame


def forecast():
    now = datetime.now(timezone.utc)
    frame = fixture(1)
    frame["date"] = (now.date() + timedelta(days=1)).isoformat()
    frame["retrieved_at"] = now.isoformat()
    return frame, now


class DatasetTests(unittest.TestCase):
    def test_common_dates_and_previous_calendar_day(self):
        frame = fixture()
        frame.loc[10, "temperature_mean"] = np.nan
        frame.loc[20, "wind_speed_coverage"] = .5
        frame = frame.drop(index=30)
        daily, report = prepare_dataset(frame)
        self.assertEqual(report["excluded_rows"], 2)
        self.assertTrue(daily.loc[daily.ds.eq(pd.Timestamp("2020-02-01")), "persistence"].isna().all())
        train, test = temporal_split(daily, "2020-01-01", "2021-01-31", "2021-02-01", "2021-05-14")
        self.assertLess(train.ds.max(), test.ds.min())
        with self.assertRaises(ValueError):
            temporal_split(daily, "2020-01-01", "2021-02-02", "2021-02-01", "2021-05-14")

    def test_invalid_dates_units_and_no_zero_imputation(self):
        for column, value in [("humidity_mean", 101), ("sea_level_pressure_mean", 101500), ("precipitation_sum", np.nan)]:
            frame = fixture()
            frame.loc[0, column] = value
            daily, _ = prepare_dataset(frame)
            self.assertEqual(len(daily), 499)
        frame = fixture()
        with self.assertRaises(ValueError):
            prepare_dataset(pd.concat([frame, frame.iloc[:1]]))
        with self.assertRaises(ValueError):
            prepare_dataset(frame.drop(columns="temperature_coverage"))

    def test_two_fits_same_targets_no_refit_at_test_origins(self):
        daily, _ = prepare_dataset(fixture())
        train, test = temporal_split(daily, "2020-01-01", "2021-01-31", "2021-02-01", "2021-05-14")
        with patch("air_quality_prediction.models.prophet_weather.Prophet") as prophet:
            prophet.return_value.predict.side_effect = lambda frame: pd.DataFrame({"yhat": np.full(len(frame), 20.)})
            _, predictions, scores = train_evaluate(train, test)
        self.assertEqual(prophet.call_count, 2)
        calls = prophet.return_value.fit.call_args_list
        self.assertEqual(len(calls), 2)
        pd.testing.assert_frame_equal(calls[0].args[0][["ds", "y"]], calls[1].args[0][["ds", "y"]])
        self.assertEqual(set(scores.n_observations), {len(predictions)})

    def test_forecast_missing_stale_and_wrong_date(self):
        frame, now = forecast()
        target = now.date() + timedelta(days=1)
        row, _ = forecast_input(frame, target, now)
        self.assertEqual(row["ds"], target.isoformat())
        for modified in [frame.drop(columns="humidity_mean"), frame.assign(retrieved_at=(now-timedelta(hours=25)).isoformat()),
                         frame.assign(retrieved_at=(now+timedelta(hours=1)).isoformat()), frame.assign(precipitation_sum=np.nan),
                         frame.assign(wind_speed_coverage=.5)]:
            with self.assertRaises((ValueError, KeyError)):
                forecast_input(modified, target, now)
        with self.assertRaises(ValueError):
            forecast_input(frame, target+timedelta(days=1), now)


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(api.app)
        api.app.state.serving = True
        now = datetime.now(timezone.utc).date()
        self.daily = pd.DataFrame({"date": [(now-timedelta(days=3)).isoformat()], "concentration": [15.]})
        metadata = {"train_end": "2020-01-01", "regressors": REGRESSORS, "weather_units": UNITS}
        api.app.state.models = {n: {"name": f"prophet-no2-{n}", "version": "1", "uri": f"models:/prophet-no2-{n}/1", "metadata": metadata} for n in ["baseline", "weather"]}
        api.app.state.version = "1"
        api.app.state.metadata = metadata
        api.app.state.store = Mock()
        api.app.state.store.read_csv.return_value = forecast()[0]
        self.data = patch.object(api, "current_data", return_value=(self.daily, {}, "test"))
        self.data.start()
        self.addCleanup(self.data.stop)

    def test_dates_and_legacy_endpoint(self):
        with patch.object(api, "invoke", return_value=15.):
            old = self.client.post("/predict").json()
            baseline = self.client.post("/predict?tomorrow=true").json()
            weather = self.client.post("/predict/weather").json()
        self.assertEqual(old["horizon_from_last_observation_days"], 1)
        self.assertEqual(baseline["target_date"], weather["target_date"])
        self.assertEqual(weather["horizon_from_last_observation_days"], 4)

    def test_weather_failure_isolated(self):
        api.app.state.store.read_csv.side_effect = ValueError("météo absente")
        with patch.object(api, "invoke", return_value=15.), patch.object(api.requests, "get"):
            self.assertEqual(self.client.post("/predict/weather").status_code, 503)
            self.assertEqual(self.client.post("/predict").status_code, 200)
            self.assertEqual(self.client.get("/health").status_code, 200)
            self.assertEqual(self.client.get("/history").status_code, 200)

    def test_serving_contract(self):
        with patch.object(api.requests, "post") as post:
            post.return_value.json.return_value = {"predictions": [{"yhat": 12.}]}
            self.assertEqual(api.invoke("baseline", {"ds": "2026-01-01"}), 12.)
            self.assertEqual(post.call_args.kwargs["json"], {"dataframe_records": [{"ds": "2026-01-01"}]})


class IncrementalTests(unittest.TestCase):
    def test_daily_job_avoids_raw_history_and_rejects_invalid_revision(self):
        store = S3Store(client=MemoryS3(), bucket="test")
        transform = script("transform_pollution")
        raw = pd.DataFrame({"Date de début": pd.date_range("2020-01-01", periods=40), "code site": "FR04004", "valeur": 20, "validité": 1})
        store.write_bytes("raw/geodair/no2_history.csv", raw.to_csv(sep=";", index=False).encode())
        transform.run(True, store)
        before = store.read_json(DATA_POINTER)
        new = raw.iloc[-7:].copy()
        new["valeur"] = 30
        key = "raw/geodair/incremental/new/no2.csv"
        store.write_bytes(key, new.to_csv(sep=";", index=False).encode())
        store.write_json({"start_date": "2020-02-03T00:00:00+00:00", "end_date": "2020-02-10T00:00:00+00:00", "pollutants": {"no2": {"raw_key": key}}}, "metadata/geodair_no2_latest.json")
        with patch.object(store, "list_files", side_effect=AssertionError("full history")):
            transform.run(True, store, incremental=True)
        daily, _, _ = load_data(store)
        self.assertEqual(daily.concentration.iloc[-1], 30)
        self.assertNotEqual(before, store.read_json(DATA_POINTER))
        before = store.read_json(DATA_POINTER)
        new.iloc[-1, new.columns.get_loc("validité")] = -1
        store.write_bytes(key, new.to_csv(sep=";", index=False).encode())
        with self.assertRaises(ValueError):
            transform.run(True, store, incremental=True)
        self.assertEqual(before, store.read_json(DATA_POINTER))
