"""Daily residual hybrid from notebook 003; all lag features precede the target."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from prophet import Prophet
from prophet.serialize import model_from_json, model_to_json
from xgboost import XGBRegressor

FEATURES = ['hier', 'avant_hier', 'moy_7j', 'jour_semaine', 'mois', 'residu_hier']
PARAMS = dict(n_estimators=300, max_depth=3, learning_rate=0.05, random_state=42, n_jobs=1)


def daily_series(frame, pollutant):
    """Keep calendar gaps: never interpolate a target using future observations."""
    dates = pd.to_datetime(frame['date'], utc=True).dt.tz_localize(None)
    if dates.duplicated().any():
        raise ValueError('Duplicate daily dates')
    values = pd.to_numeric(frame[f'{pollutant.lower()}_value'], errors='raise')
    series = pd.Series(values.to_numpy(), index=dates, name='y').sort_index().asfreq('D')
    series = series.where(np.isfinite(series) & series.ge(0))
    # Exclude today, which may contain only part of the day's measurements.
    series = series.loc[series.index < pd.Timestamp.now(tz='UTC').tz_localize(None).normalize()]
    if series.dropna().empty:
        raise ValueError(f'No valid observations for {pollutant}')
    return series.loc[series.first_valid_index():series.last_valid_index()]


def prophet_fit(series):
    frame = series.rename_axis('ds').reset_index(name='y').dropna()
    return Prophet(uncertainty_samples=0).fit(frame)


def baseline(model, index):
    return pd.Series(model.predict(pd.DataFrame({'ds': index}))['yhat'].to_numpy(), index=index)


def features(series, predictions):
    frame = pd.DataFrame({'y': series, 'prophet': predictions})
    frame['hier'] = series.shift(1)
    frame['avant_hier'] = series.shift(2)
    frame['moy_7j'] = series.shift(1).rolling(7).mean()
    frame['residu_hier'] = (series - predictions).shift(1)
    frame['jour_semaine'] = frame.index.day_of_week
    frame['mois'] = frame.index.month
    return frame


def out_of_fold(series, warmup=730, fold_days=365):
    """Each Prophet prediction is made using only dates before its fold."""
    predictions = pd.Series(np.nan, index=series.index)
    for start in range(warmup, len(series), fold_days):
        train = series.iloc[:start]
        if train.notna().sum() < warmup * 0.8:
            raise ValueError('Insufficient historical coverage for Prophet')
        target = series.index[start:start + fold_days]
        predictions.loc[target] = baseline(prophet_fit(train), target)
    return predictions


class Hybrid:
    def __init__(self, prophet, residual):
        self.prophet = prophet
        self.residual = residual

    @classmethod
    def fit(cls, series, warmup=730, fold_days=365):
        if len(series) < warmup + 90:
            raise ValueError(f'At least {warmup + 90} calendar days are required')
        oof = out_of_fold(series, warmup, fold_days)
        frame = features(series, oof).dropna(subset=['y', 'prophet'])
        if len(frame) < 60:
            raise ValueError('Too few residual training targets')
        residual = XGBRegressor(**PARAMS)
        residual.fit(frame[FEATURES], frame['y'] - frame['prophet'])
        return cls(prophet_fit(series), residual)

    def predict_next(self, history):
        if len(history) < 7 or history.iloc[-7:].isna().any():
            raise ValueError('Seven consecutive valid daily observations are required')
        if not history.index.equals(pd.date_range(history.index[0], periods=len(history), freq='D')):
            raise ValueError('History must have a consecutive daily calendar')
        target = history.index[-1] + pd.Timedelta(days=1)
        extended = history.reindex(history.index.append(pd.DatetimeIndex([target])))
        prophet = baseline(self.prophet, extended.index)
        row = features(extended, prophet).iloc[[-1]]
        value = float(prophet.iloc[-1] + self.residual.predict(row[FEATURES])[0])
        if not np.isfinite(value):
            raise ValueError('Non-finite model prediction')
        return pd.DataFrame({'date': [target.strftime('%Y-%m-%d')], 'prediction': [max(0., value)]})

    def save(self, directory):
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        (path / 'prophet.json').write_text(model_to_json(self.prophet))
        self.residual.save_model(path / 'xgboost.json')
        (path / 'features.json').write_text(json.dumps(FEATURES))

    @classmethod
    def load(cls, directory):
        path = Path(directory)
        if json.loads((path / 'features.json').read_text()) != FEATURES:
            raise ValueError('Unsupported model feature schema')
        residual = XGBRegressor()
        residual.load_model(path / 'xgboost.json')
        return cls(model_from_json((path / 'prophet.json').read_text()), residual)


def evaluate(series, holdout_days=90, warmup=730, fold_days=365):
    """Frozen model; J+1 rolling evaluation uses only already observed lags."""
    if holdout_days < 30:
        raise ValueError('Use at least 30 holdout days')
    model = Hybrid.fit(series.iloc[:-holdout_days], warmup, fold_days)
    actual, predictions, persistence = [], [], []
    for offset in range(len(series) - holdout_days, len(series)):
        history = series.iloc[max(0, offset - 7):offset]
        if pd.isna(series.iloc[offset]) or history.isna().any():
            continue
        actual.append(series.iloc[offset])
        predictions.append(model.predict_next(history)['prediction'].iloc[0])
        persistence.append(history.iloc[-1])
    if len(actual) < holdout_days * .8:
        raise ValueError('Less than 80% of holdout dates can be evaluated')
    error = np.asarray(actual) - predictions
    naive = np.asarray(actual) - persistence
    return {'mae': float(np.abs(error).mean()), 'rmse': float(np.sqrt((error ** 2).mean())),
            'persistence_mae': float(np.abs(naive).mean()),
            'persistence_rmse': float(np.sqrt((naive ** 2).mean())), 'evaluated_days': len(actual)}
