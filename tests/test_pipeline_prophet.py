import unittest

import pandas as pd

from air_quality_prediction.pipeline_prophet import transform


class PollutionTransformTests(unittest.TestCase):
    def test_duplicates_invalid_rows_and_station_weighting(self):
        rows = []
        for day in pd.date_range('2026-01-01', periods=35):
            for station, value in [('FR04004', 10), ('FR04014', 30)]:
                rows.append({'Date de début': str(day), 'code site': station, 'valeur': value, 'validité': 1})
        raw = pd.DataFrame(rows)
        duplicate = raw.iloc[[0]]
        invalid = duplicate.assign(valeur=-5)
        daily, rejected, report = transform(pd.concat([raw, duplicate, invalid]))
        self.assertTrue(daily['concentration'].eq(20).all())
        self.assertEqual(len(rejected), 1)
        self.assertEqual(report['daily_rows'], 35)

    def test_empty_day_is_not_silently_imputed(self):
        dates = pd.date_range('2026-01-01', periods=35).delete(10)
        raw = pd.DataFrame({'Date de début': dates, 'code site': 'FR04004', 'valeur': 10, 'validité': 1})
        with self.assertRaises(ValueError):
            transform(raw)
