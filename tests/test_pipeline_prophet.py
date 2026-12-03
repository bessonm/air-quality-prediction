import unittest
import pandas as pd
from air_quality_prediction.pollution import transform_pollution
from air_quality_prediction.models.prophet_baseline import prepare_daily


class PollutionTransformTests(unittest.TestCase):
    def setUp(self):
        rows = []
        for day in pd.date_range('2026-01-01', periods=35):
            for station, value in [('FR04004', 10), ('FR04014', 30)]:
                rows.append({'Date de début': str(day), 'code site': station, 'valeur': value, 'validité': 1})
        self.raw = pd.DataFrame(rows)

    def test_duplicates_invalid_rows_and_station_weighting(self):
        duplicate = self.raw.iloc[[0]]
        invalid = duplicate.assign(valeur=-5)
        _, _, daily, rejected, report = transform_pollution([pd.concat([self.raw, duplicate, invalid])], 'no2')
        self.assertTrue(daily['no2_value'].eq(20).all())
        self.assertEqual(len(rejected), 1)
        self.assertEqual(report['daily_rows'], 35)

    def test_revision_invalidates_previous_measurement(self):
        revision = self.raw.iloc[[0]].assign(validité=-1)
        _, _, daily, _, _ = transform_pollution([self.raw, revision], 'no2')
        self.assertEqual(daily['no2_value'].iloc[0], 30)

    def test_empty_day_is_not_silently_imputed(self):
        raw = self.raw.loc[~self.raw['Date de début'].str.startswith('2026-01-10')]
        _, _, daily, _, _ = transform_pollution([raw], 'no2')
        with self.assertRaises(ValueError):
            prepare_daily(daily.rename(columns={'no2_value': 'concentration'}).reset_index())

    def test_pm25_path_still_works(self):
        _, _, daily, _, _ = transform_pollution([self.raw], 'pm25')
        self.assertTrue(daily['pm25_value'].eq(10).all())
