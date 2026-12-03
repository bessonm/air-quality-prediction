"""Deux Prophet figés évalués sur les mêmes dates, avec météo observée."""
import numpy as np
import pandas as pd
from prophet import Prophet

from air_quality_prediction.weather import REGRESSORS, daily_dates, weather_values

PARAMETERS = {"daily_seasonality": False, "uncertainty_samples": 0}
PROTOCOL = "fixed_models_observed_target_weather_UTC"
LIMITATIONS = (
    "Météo observée du jour cible, pas une validation avec prévisions archivées. "
    "Modèles figés après train_end, sans réentraînement aux origines de test. "
    "Persistance = observation de la veille, disponibilité supposée à l'origine. "
    "Le retard réel de publication Geod'air n'est pas simulé. "
    "Journées UTC ; fuseau des exports Geod'air supposé UTC, à confirmer. "
    "Station Montsouris et maille Open-Meteo distinctes."
)


def prepare_dataset(frame, regressors=REGRESSORS, target_column="no2_value"):
    dates = daily_dates(frame["date"])
    target = pd.to_numeric(frame[target_column], errors="coerce")
    target = target.where(np.isfinite(target) & target.ge(0))
    weather = weather_values(frame, regressors)
    daily = pd.DataFrame({"ds": dates, "y": target}).join(weather).sort_values("ds")
    # La persistance est une jointure à J-1, jamais le dernier jour non manquant.
    previous = daily[["ds", "y"]].copy()
    previous["ds"] += pd.Timedelta(days=1)
    daily = daily.merge(previous.rename(columns={"y": "persistence"}), on="ds", how="left", validate="one_to_one")
    report = {"source_rows": len(daily), "coverage": weather.notna().mean().to_dict(),
              "missing_target": int(target.isna().sum())}
    common = daily.dropna(subset=["y", *regressors]).reset_index(drop=True)
    report["common_rows"] = len(common)
    report["excluded_rows"] = len(daily) - len(common)
    return common, report


def temporal_split(daily, train_start, train_end, test_start, test_end):
    a, b, c, d = map(pd.Timestamp, (train_start, train_end, test_start, test_end))
    if not a <= b < c <= d:
        raise ValueError("Périodes invalides : train_start <= train_end < test_start <= test_end")
    train = daily.loc[daily.ds.between(a, b)].copy()
    test = daily.loc[daily.ds.between(c, d)].dropna(subset=["persistence"]).copy()
    if len(train) < 365 or len(test) < 90:
        raise ValueError("Prévoir au moins 365 observations communes d'entraînement et 90 de test")
    return train, test


def train_evaluate(train, test, regressors=REGRESSORS):
    models = {}
    predictions = test[["ds", "y", "persistence"]].reset_index(drop=True)
    for name, columns in [("baseline", []), ("weather", regressors)]:
        model = Prophet(**PARAMETERS)
        for column in columns:
            model.add_regressor(column)
        model.fit(train[["ds", "y", *columns]], seed=42)
        predictions[name] = model.predict(test[["ds", *columns]])["yhat"].to_numpy()
        models[name] = model
    rows = []
    for name in ["persistence", "baseline", "weather"]:
        error = predictions[name] - predictions.y
        if not np.isfinite(error).all():
            raise ValueError("Prédictions non finies")
        rows.append({"model": name, "mae": float(error.abs().mean()),
                     "rmse": float(np.sqrt((error ** 2).mean())), "n_observations": len(error)})
    scores = pd.DataFrame(rows).set_index("model")
    for reference in ["baseline", "persistence"]:
        denominator = scores.loc[reference, "mae"]
        scores[f"mae_improvement_vs_{reference}_pct"] = (
            100 * (1 - scores.mae / denominator) if denominator else np.nan)
    return models, predictions, scores
