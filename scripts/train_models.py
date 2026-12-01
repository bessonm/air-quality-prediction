"""Train both hybrids, version in MLflow, publish an immutable S3 release."""
import argparse
import hashlib
from importlib.metadata import version as package_version
import io
import json
import os
import sys
from pathlib import Path
import sqlite3
import tempfile
import uuid


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--holdout-days', type=int, default=90)
    args = parser.parse_args()
    import boto3
    from botocore.exceptions import ClientError
    import mlflow
    import pandas as pd
    from mlflow.models import infer_signature
    from air_quality_prediction.mlops.hybrid import Hybrid, PARAMS, daily_series, evaluate

    bucket = os.environ['AIR_QUALITY_BUCKET']
    revision = os.environ['AIRROUTE_CODE_REVISION']
    image = os.environ['SOURCE_IMAGE']
    if revision == 'unknown':
        raise ValueError('Build the training image with GIT_REVISION first')
    s3 = boto3.client('s3')
    release_id = uuid.uuid4().hex
    raw = s3.get_object(Bucket=bucket, Key='curated/daily/pollution.csv')['Body'].read()
    digest = hashlib.sha256(raw).hexdigest()
    dataset_key = f'artifacts/datasets/{digest}.csv'
    s3.put_object(Bucket=bucket, Key=dataset_key, Body=raw)
    frame = pd.read_csv(io.BytesIO(raw))
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        db = root / 'mlflow.db'
        try:
            s3.download_file(bucket, 'metadata/mlflow/registry.db', str(db))
        except ClientError as error:
            if error.response['Error']['Code'] not in ('404', 'NoSuchKey', 'NotFound'):
                raise
        mlflow.set_tracking_uri(f'sqlite:///{db}')
        client = mlflow.MlflowClient()
        experiment_name = 'airroute-prophet-xgboost'
        experiment = client.get_experiment_by_name(experiment_name)
        experiment_id = experiment.experiment_id if experiment else client.create_experiment(
            experiment_name, artifact_location=f's3://{bucket}/artifacts/mlflow')
        release = {'release_id': release_id, 'git_revision': revision, 'image': image, 'dataset_sha256': digest,
                   'dataset_key': dataset_key, 'models': {}}
        try:
            for pollutant in ('NO2', 'PM25'):
                series = daily_series(frame, pollutant)
                with mlflow.start_run(experiment_id=experiment_id, run_name=f'{pollutant}-{release_id}') as run:
                    mlflow.set_tags({'git_revision': revision, 'image': image, 'dataset_sha256': digest, 'pollutant': pollutant,
                                     'protocol': 'J+1 chronological holdout; rolling observed lags; no weather'})
                    mlflow.log_params({**PARAMS, 'holdout_days': args.holdout_days, 'warmup_days': 730,
                                       'fold_days': 365, 'training_end': str(series.index[-1].date())})
                    metrics = evaluate(series, args.holdout_days)
                    mlflow.log_metrics(metrics)
                    model = Hybrid.fit(series)
                    artifact = root / pollutant
                    model.save(artifact)
                    history = pd.DataFrame({'date': series.index[-7:].strftime('%Y-%m-%d'),
                                            'value': series.iloc[-7:].to_numpy(dtype=float)})
                    prediction = model.predict_next(series.iloc[-7:])
                    info = mlflow.pyfunc.log_model(
                        name='hybrid', python_model=str(ROOT / 'src/air_quality_prediction/mlops/pyfunc_model.py'),
                        artifacts={'hybrid': str(artifact)},
                        code_paths=[str(ROOT / 'src/air_quality_prediction')],
                        signature=infer_signature(history, prediction), input_example=history,
                        pip_requirements=[f'{name}=={package_version(name)}'
                                          for name in ['mlflow', 'prophet', 'xgboost', 'pandas', 'numpy']])
                    # Version source is the direct artifact URI: deployments need no live tracking server.
                    name = f'airroute-{pollutant.lower()}-prophet-xgboost'
                    try:
                        client.get_registered_model(name)
                    except mlflow.exceptions.MlflowException as error:
                        if error.error_code != 'RESOURCE_DOES_NOT_EXIST':
                            raise
                        client.create_registered_model(name)
                    version = client.create_model_version(name, source=info.artifact_path, run_id=run.info.run_id)
                    loaded = mlflow.pyfunc.load_model(info.model_uri)
                    result = loaded.predict(history)
                    if not result.equals(prediction):
                        # Serialization can introduce sub-ULP differences.
                        import numpy as np
                        np.testing.assert_allclose(result['prediction'], prediction['prediction'], rtol=1e-6)
                    release['models'][pollutant] = {'name': name, 'version': version.version,
                        'run_id': run.info.run_id, 'source': info.artifact_path,
                        'training_end': str(series.index[-1].date()), 'metrics': metrics,
                        'history': history.to_dict(orient='records')}
            # Publication is atomic at manifest level: both models must pass reload/prediction.
            key = f'artifacts/releases/{release_id}.json'
            s3.put_object(Bucket=bucket, Key=key, Body=json.dumps(release).encode(), ContentType='application/json')
            print(f'RELEASE_ID={release_id}', flush=True)
            output = os.getenv('RELEASE_OUTPUT', '/tmp/release-id')
            Path(output).write_text(release_id + '\n')
        finally:
            # sqlite backup gives a consistent snapshot even when connections remain pooled.
            snapshot = root / 'snapshot.db'
            with sqlite3.connect(db) as source, sqlite3.connect(snapshot) as destination:
                source.backup(destination)
            s3.upload_file(str(snapshot), bucket, f'metadata/mlflow/snapshots/{release_id}.db')
            s3.upload_file(str(snapshot), bucket, 'metadata/mlflow/registry.db')


if __name__ == '__main__':
    main()
