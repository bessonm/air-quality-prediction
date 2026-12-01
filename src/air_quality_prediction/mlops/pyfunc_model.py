"""MLflow model stored as code, with Prophet/XGBoost JSON artifacts."""
import mlflow
import pandas as pd
from air_quality_prediction.mlops.hybrid import Hybrid


class DailyHybrid(mlflow.pyfunc.PythonModel):
    def load_context(self, context):
        self.model = Hybrid.load(context.artifacts['hybrid'])

    def predict(self, context, model_input, params=None):
        dates = pd.to_datetime(model_input['date'], errors='raise')
        history = pd.Series(model_input['value'].to_numpy(dtype=float), index=dates)
        if not history.index.is_monotonic_increasing or history.index.has_duplicates:
            raise ValueError('History must be sorted with unique dates')
        return self.model.predict_next(history)


mlflow.models.set_model(DailyHybrid())
