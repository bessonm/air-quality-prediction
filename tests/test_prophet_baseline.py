import unittest
from unittest.mock import patch

import pandas as pd

from air_quality_prediction.models.prophet_baseline import evaluate, prepare_daily


class DailyDataTests(unittest.TestCase):
    def setUp(self):
        self.frame = pd.DataFrame({"date": pd.date_range("2026-01-01", periods=35), "concentration": range(35)})

    def test_orders_daily_data_and_accepts_etl_column(self):
        source = self.frame.rename(columns={"concentration": "no2_value"}).iloc[::-1]
        result = prepare_daily(source, "no2_value")
        self.assertEqual(list(result.columns), ["ds", "y"])
        self.assertEqual(result.iloc[0]["y"], 0)

    def test_rejects_duplicates_and_missing_days(self):
        for frame in [pd.concat([self.frame, self.frame.iloc[:1]]), self.frame.drop(index=5)]:
            with self.subTest(), self.assertRaises(ValueError):
                prepare_daily(frame)

    def test_rejects_invalid_values(self):
        for value in [float("nan"), float("inf"), -1, "invalid"]:
            frame = self.frame.astype({"concentration": object})
            frame.loc[0, "concentration"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                prepare_daily(frame)

    def test_walk_forward_never_trains_on_target(self):
        daily = prepare_daily(self.frame)
        with patch("air_quality_prediction.models.prophet_baseline.fit_model", side_effect=lambda df: df.copy()) as fit:
            with patch("air_quality_prediction.models.prophet_baseline.predict_next_day", side_effect=lambda df: {
                "target_date": (df.iloc[-1]["ds"] + pd.Timedelta(days=1)).date().isoformat(),
                "prediction": float(df.iloc[-1]["y"]),
            }):
                predictions, scores = evaluate(daily, 3)
        self.assertEqual([len(call.args[0]) for call in fit.call_args_list], [32, 33, 34])
        self.assertEqual(predictions["observed"].tolist(), [32, 33, 34])
        self.assertEqual(scores["persistence"]["mae"], 1.0)


if __name__ == "__main__":
    unittest.main()
