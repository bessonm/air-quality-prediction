"""Offline scientific and serialization tests using real Prophet/XGBoost/MLflow."""
import json
from pathlib import Path
from unittest.mock import patch

import mlflow
import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from air_quality_prediction.mlops.hybrid import Hybrid, daily_series, evaluate, features, out_of_fold

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope='module')
def series():
    dates = pd.date_range('2018-01-01', periods=1000)
    t = np.arange(len(dates))
    return pd.Series(20 + 3 * np.sin(t * 2 * np.pi / 7) + .002 * t, index=dates, name='y')


def test_lags_never_depend_on_target_or_future(series):
    predicted = pd.Series(20., index=series.index)
    original = features(series, predicted)
    modified = series.copy()
    modified.iloc[800:] += 1000
    changed = features(modified, predicted)
    columns = ['hier', 'avant_hier', 'moy_7j', 'residu_hier']
    pd.testing.assert_series_equal(original.iloc[800][columns], changed.iloc[800][columns])


def test_prophet_folds_are_strictly_out_of_sample(series):
    latest_train = None

    def fit(train):
        nonlocal latest_train
        latest_train = train.index.max()
        return object()

    def predict(model, dates):
        assert latest_train < dates.min()
        return pd.Series(1., index=dates)

    with patch('air_quality_prediction.mlops.hybrid.prophet_fit', side_effect=fit), \
         patch('air_quality_prediction.mlops.hybrid.baseline', side_effect=predict):
        result = out_of_fold(series, warmup=730, fold_days=90)
    assert result.iloc[:730].isna().all()
    assert result.iloc[730:].notna().all()


def test_daily_input_preserves_gaps_and_excludes_partial_today():
    today = pd.Timestamp.now(tz='UTC').normalize().tz_localize(None)
    frame = pd.DataFrame({'date': [today - pd.Timedelta(days=3), today - pd.Timedelta(days=1), today],
                          'no2_value': [10, 20, 999]})
    result = daily_series(frame, 'NO2')
    assert len(result) == 3
    assert pd.isna(result.iloc[1])
    assert result.iloc[-1] == 20


def test_real_hybrid_mlflow_registry_reload_and_dashboard(series, tmp_path, monkeypatch):
    monkeypatch.setenv('MLFLOW_ENABLE_TELEMETRY', 'false')
    metrics = evaluate(series, holdout_days=30)
    assert metrics['evaluated_days'] == 30
    assert metrics['mae'] < 10
    hybrid = Hybrid.fit(series)
    artifact = tmp_path / 'hybrid'
    hybrid.save(artifact)
    expected = hybrid.predict_next(series.iloc[-7:])
    pd.testing.assert_frame_equal(Hybrid.load(artifact).predict_next(series.iloc[-7:]), expected)
    with pytest.raises(ValueError, match='Seven consecutive'):
        hybrid.predict_next(series.iloc[-3:])
    mlflow.set_tracking_uri(f'sqlite:///{tmp_path / "mlflow.db"}')
    client = mlflow.MlflowClient()
    experiment = client.create_experiment('offline', artifact_location=(tmp_path / 'artifacts').as_uri())
    history = pd.DataFrame({'date': series.index[-7:].strftime('%Y-%m-%d'), 'value': series.iloc[-7:].to_numpy()})
    with mlflow.start_run(experiment_id=experiment) as run:
        info = mlflow.pyfunc.log_model(
            name='hybrid', python_model=str(ROOT / 'src/air_quality_prediction/mlops/pyfunc_model.py'),
            artifacts={'hybrid': str(artifact)}, code_paths=[str(ROOT / 'src/air_quality_prediction')],
            input_example=history, signature=mlflow.models.infer_signature(history, expected),
            pip_requirements=[])
        client.create_registered_model('offline-no2')
        version = client.create_model_version('offline-no2', source=info.artifact_path, run_id=run.info.run_id)
        source = client.get_model_version('offline-no2', version.version).source
        downloaded = mlflow.artifacts.download_artifacts(artifact_uri=source, dst_path=str(tmp_path / 'download'))
        loaded = mlflow.pyfunc.load_model(downloaded)
        np.testing.assert_allclose(loaded.predict(history)['prediction'], expected['prediction'])
    manifest = {'release_id': 'a' * 32, 'git_revision': 'test', 'models': {}}
    for pollutant in ['NO2', 'PM25']:
        manifest['models'][pollutant] = {'local_path': str(Path(downloaded).relative_to(tmp_path)),
            'version': version.version, 'run_id': run.info.run_id, 'metrics': metrics,
            'history': history.to_dict(orient='records')}
    (tmp_path / 'manifest.json').write_text(json.dumps(manifest))
    monkeypatch.setenv('AIRROUTE_RELEASE_DIR', str(tmp_path))
    app = AppTest.from_file(str(ROOT / 'dashboard/app.py')).run(timeout=30)
    assert not app.exception and not app.error
    app.button[0].click().run(timeout=30)
    assert not app.exception and not app.error
    assert 'µg/m³' in app.metric[0].value
    app.sidebar.selectbox[0].select('PM25').run(timeout=30)
    app.button[0].click().run(timeout=30)
    assert not app.exception and not app.error
