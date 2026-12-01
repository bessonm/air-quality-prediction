"""Exercise the production training/publishing/preparation entry points offline."""
import io
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from botocore.exceptions import ClientError
import mlflow
import numpy as np
import pandas as pd
import pytest

import prepare_release
import train_models
from air_quality_prediction.mlops.hybrid import Hybrid


class MemoryS3:
    def __init__(self):
        self.objects = {}

    def get_object(self, Bucket, Key):
        if Key not in self.objects:
            raise ClientError({'Error': {'Code': '404', 'Message': 'Not found'}}, 'GetObject')
        return {'Body': io.BytesIO(self.objects[Key])}

    def put_object(self, Bucket, Key, Body, **kwargs):
        self.objects[Key] = Body

    def upload_file(self, Filename, Bucket, Key, **kwargs):
        self.objects[Key] = Path(Filename).read_bytes()

    def download_file(self, Bucket, Key, Filename, **kwargs):
        Path(Filename).write_bytes(self.get_object(Bucket, Key)['Body'].read())

    def get_paginator(self, operation):
        assert operation == 'list_objects_v2'
        return SimpleNamespace(paginate=self.paginate)

    def paginate(self, Bucket, Prefix, Delimiter='/'):
        contents, directories = [], set()
        for key, body in list(self.objects.items()):
            if key.startswith(Prefix):
                suffix = key[len(Prefix):]
                if Delimiter in suffix:
                    directories.add(Prefix + suffix.split(Delimiter)[0] + Delimiter)
                else:
                    contents.append({'Key': key, 'Size': len(body)})
        yield {'Contents': contents, 'CommonPrefixes': [{'Prefix': key} for key in directories]}


def test_training_persists_registry_versions_and_prepares_both_models(tmp_path, monkeypatch):
    s3 = MemoryS3()
    dates = pd.date_range('2018-01-01', periods=1000)
    t = np.arange(len(dates))
    series = pd.Series(20 + np.sin(t * 2 * np.pi / 7), index=dates)
    frame = pd.DataFrame({'date': dates, 'no2_value': series.to_numpy(), 'pm25_value': series.to_numpy()})
    s3.objects['curated/daily/pollution.csv'] = frame.to_csv(index=False).encode()
    # The scientific fitting/evaluation is exercised with real algorithms in test_mlops.
    # Reuse a fitted model here to test two successive complete publications quickly.
    fitted = Hybrid.fit(series)
    monkeypatch.setenv('AIR_QUALITY_BUCKET', 'test-bucket')
    monkeypatch.setenv('AIRROUTE_CODE_REVISION', 'revision-test')
    monkeypatch.setenv('SOURCE_IMAGE', 'test-image@sha256:' + 'a' * 64)
    monkeypatch.setenv('RELEASE_OUTPUT', str(tmp_path / 'release-id'))
    from mlflow.store.artifact.s3_artifact_repo import S3ArtifactRepository
    with patch('boto3.client', return_value=s3), \
         patch.object(S3ArtifactRepository, '_get_s3_client', return_value=s3), \
         patch.object(Hybrid, 'fit', return_value=fitted), \
         patch('air_quality_prediction.mlops.hybrid.evaluate', return_value={'mae': 1., 'rmse': 2.}):
        for expected_version in ['1', '2']:
            monkeypatch.setattr('sys.argv', ['train_models.py'])
            train_models.main()
            release_id = (tmp_path / 'release-id').read_text().strip()
            release = json.loads(s3.objects[f'artifacts/releases/{release_id}.json'])
            assert set(release['models']) == {'NO2', 'PM25'}
            assert all(str(spec['version']) == expected_version for spec in release['models'].values())
            assert 'metadata/mlflow/registry.db' in s3.objects
            assert f'metadata/mlflow/snapshots/{release_id}.db' in s3.objects
        output = tmp_path / 'deployed'
        monkeypatch.setattr('sys.argv', ['prepare_release.py', '--release', release_id, '--image', 'test-image@sha256:' + 'a' * 64, '--output', str(output)])
        prepare_release.main()
        monkeypatch.setattr('sys.argv', ['prepare_release.py', '--release', release_id,
            '--image', 'different-image', '--output', str(tmp_path / 'rejected')])
        with pytest.raises(ValueError, match='image digest'):
            prepare_release.main()
        assert not (tmp_path / 'rejected').exists()
    deployed = json.loads((output / 'manifest.json').read_text())
    # No AWS client or server is available from this point: inference is local.
    with patch('boto3.client', side_effect=AssertionError('AWS forbidden during inference')):
        for spec in deployed['models'].values():
            model = mlflow.pyfunc.load_model(str(output / spec['local_path']))
            result = model.predict(pd.DataFrame(spec['history']))
            assert len(result) == 1 and result['prediction'].iloc[0] > 0
