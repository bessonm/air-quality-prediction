import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import pandas as pd
import requests

from air_quality_prediction.pipeline_prophet import run, active_data_dir
from air_quality_prediction.update_prophet_data import refresh


class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.raw = self.root / 'history.csv'
        self.frame = pd.DataFrame({'Date de début': pd.date_range('2026-01-01', periods=35),
                                   'code site': 'FR04004', 'valeur': 10, 'validité': 1, 'Polluant': 'NO2'})
        self.frame.to_csv(self.raw, sep=';', index=False)
        # Le bootstrap seul a le droit d'appeler train.
        with patch('air_quality_prediction.pipeline_prophet.train'):
            self.initial = run([self.raw], self.root)
        self.model_pointer = (self.root / 'latest.json').read_bytes()
        self.client = Mock()
        self.incoming = pd.DataFrame({'Date de début': pd.date_range('2026-01-29', periods=8),
                                      'code site': 'FR04004', 'valeur': 20, 'validité': 1, 'Polluant': 'NO2'})
        def download(**kwargs):
            target = kwargs['directory'] / kwargs['filename']
            self.incoming.to_csv(target, sep=';', index=False)
            return target
        self.client.download_measurements_chunked_csv.side_effect = download

    def test_updates_without_training_then_noop(self):
        with patch('air_quality_prediction.pipeline_prophet.train', side_effect=AssertionError('No retraining')):
            result = refresh(self.root, client=self.client, today='2026-02-06')
            self.assertEqual(result['status'], 'updated')
            self.assertEqual(result['last_observation'], '2026-02-05')
            self.assertEqual(self.client.download_measurements_chunked_csv.call_args.kwargs['date_debut'], '29/01/2026 00:00')
            published = active_data_dir(self.root)
            result2 = refresh(self.root, client=self.client, today='2026-02-06', overlap_days=8)
            self.assertEqual(result2['status'], 'unchanged')
            self.assertEqual(active_data_dir(self.root), published)
            self.assertEqual(len(pd.read_csv(published / 'daily.csv')), 36)
        self.assertEqual((self.root / 'latest.json').read_bytes(), self.model_pointer)

    def test_download_failure_preserves_versions(self):
        self.client.download_measurements_chunked_csv.side_effect = requests.Timeout('timeout')
        with self.assertRaises(requests.Timeout):
            refresh(self.root, client=self.client, today='2026-02-06')
        self.assertEqual(active_data_dir(self.root), self.initial)
        self.assertEqual((self.root / 'latest.json').read_bytes(), self.model_pointer)

    def test_invalid_revision_blocks_publication(self):
        self.incoming['validité'] = -1
        with self.assertRaises(ValueError):
            refresh(self.root, client=self.client, today='2026-02-06')
        self.assertEqual(active_data_dir(self.root), self.initial)

    def test_gap_blocks_publication(self):
        self.incoming = self.incoming.iloc[:1].copy()
        self.incoming['Date de début'] = pd.Timestamp('2026-02-07')
        with self.assertRaises(ValueError):
            refresh(self.root, client=self.client, today='2026-02-08')
        self.assertEqual(active_data_dir(self.root), self.initial)

    def test_wrong_pollutant_blocks_publication(self):
        self.incoming['Polluant'] = 'PM2.5'
        with self.assertRaises(ValueError):
            refresh(self.root, client=self.client, today='2026-02-06')
        self.assertEqual(active_data_dir(self.root), self.initial)
