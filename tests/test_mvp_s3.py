import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from botocore.exceptions import ClientError
from air_quality_prediction.storage import S3Store
from air_quality_prediction.mvp_s3 import DATA_POINTER, MODEL_POINTER, load_data
from air_quality_prediction import api_prophet


def script(name):
    spec = importlib.util.spec_from_file_location(name, Path('scripts') / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MemoryS3:
    def __init__(self):
        self.objects = {}
        self.fail_suffix = None

    def put_object(self, Bucket, Key, Body, **kwargs):
        if self.fail_suffix and Key.endswith(self.fail_suffix):
            raise OSError('simulated upload failure')
        self.objects[Key] = Body

    def get_object(self, Bucket, Key):
        if Key not in self.objects:
            raise ClientError({'Error': {'Code': 'NoSuchKey'}}, 'GetObject')
        return {'Body': io.BytesIO(self.objects[Key])}

    def get_paginator(self, _):
        return self

    def paginate(self, Bucket, Prefix, **kwargs):
        return [{'Contents': [{'Key': k} for k in sorted(self.objects) if k.startswith(Prefix)]}]


class S3PipelineTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = MemoryS3()
        self.store = S3Store(client=self.client, bucket='test')
        self.transform = script('transform_pollution')
        self.raw = pd.DataFrame({'Date de début': pd.date_range('2026-01-01', periods=40),
                                 'code site': 'FR04004', 'valeur': range(10, 50), 'validité': 1, 'Polluant': 'NO2'})
        self.put_raw(self.raw, 'raw/geodair/no2_history.csv')

    def put_raw(self, frame, key):
        self.store.write_bytes(key, frame.to_csv(sep=';', index=False).encode())

    def test_no2_snapshot_idempotent_and_preserves_full_dataset(self):
        self.client.objects['curated/daily/pollution.csv'] = b'untouched'
        self.assertEqual(self.transform.run(True, self.store)['status'], 'updated')
        self.assertEqual(self.transform.run(True, self.store)['status'], 'unchanged')
        self.assertEqual(self.client.objects['curated/daily/pollution.csv'], b'untouched')
        self.assertEqual(len(load_data(self.store)[0]), 40)
        self.assertNotIn(MODEL_POINTER, self.client.objects)

    def test_failed_publication_keeps_previous_snapshot(self):
        self.transform.run(True, self.store)
        old = self.client.objects[DATA_POINTER]
        self.put_raw(self.raw.iloc[[-1]].assign(valeur=99), 'raw/geodair/incremental/new/no2.csv')
        self.client.fail_suffix = '/etl.json'
        with self.assertRaises(OSError):
            self.transform.run(True, self.store)
        self.assertEqual(old, self.client.objects[DATA_POINTER])

    def test_invalid_revision_prevents_publication(self):
        self.transform.run(True, self.store)
        old = self.client.objects[DATA_POINTER]
        self.put_raw(self.raw.iloc[[10]].assign(validité=-1), 'raw/geodair/incremental/new/no2.csv')
        with self.assertRaises(ValueError):
            self.transform.run(True, self.store)
        self.assertEqual(old, self.client.objects[DATA_POINTER])

    def test_ingestion_uses_data_watermark_and_only_no2(self):
        self.transform.run(True, self.store)
        from unittest.mock import Mock
        client = Mock()
        def download(**kwargs):
            self.assertEqual(kwargs['polluant'], '03')
            self.assertEqual(kwargs['date_debut'], '03/02/2026 00:00')
            path = Path(kwargs['directory']) / kwargs['filename']
            self.raw.iloc[[-1]].to_csv(path, sep=';', index=False)
            return path
        client.download_measurements_chunked_csv.side_effect = download
        with redirect_stdout(io.StringIO()):
            script('ingest_geodair').run(True, self.store, client)
        self.assertEqual(client.download_measurements_chunked_csv.call_count, 1)
        self.assertTrue(any('/incremental/' in k for k in self.client.objects))

    async def test_real_model_s3_to_api_no_retraining_on_new_data(self):
        from air_quality_prediction.models.prophet_baseline import fit_model, prepare_daily
        from prophet.serialize import model_to_json
        self.transform.run(True, self.store)
        daily, _, _ = load_data(self.store)
        model = fit_model(prepare_daily(daily))
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder/'model.json').write_text(model_to_json(model))
            (folder/'metadata.json').write_text(json.dumps({'pollutant':'NO2', 'train_end':'2026-02-09'}))
            script('publish_prophet').publish(self.store, folder)
        model_bytes = self.store.read_bytes(self.store.read_json(MODEL_POINTER)['model_key'])
        with patch.object(api_prophet, 'get_store', return_value=self.store):
            async with api_prophet.lifespan(api_prophet.app):
                before = api_prophet.health()
                new = self.raw.iloc[[-1]].copy()
                new['Date de début'] = pd.Timestamp('2026-02-10')
                self.put_raw(new, 'raw/geodair/incremental/new/no2.csv')
                with patch('air_quality_prediction.models.prophet_baseline.fit_model', side_effect=AssertionError('retraining')):
                    self.transform.run(True, self.store)
                    after = api_prophet.health()
                    forecast = api_prophet.predict()
                self.assertEqual(before['model_version'], after['model_version'])
                self.assertNotEqual(before['data_version'], after['data_version'])
                self.assertEqual(forecast['target_date'], '2026-02-11')
                self.assertEqual(model_bytes, self.store.read_bytes(self.store.read_json(MODEL_POINTER)['model_key']))
