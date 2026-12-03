"""Contrat commun : journées UTC, °C, %, m/s, mm et hPa ; aucune imputation."""
import numpy as np
import pandas as pd

REGRESSORS = ["temperature_mean", "humidity_mean", "wind_speed_mean",
              "precipitation_sum", "sea_level_pressure_mean"]
UNITS = dict(zip(REGRESSORS, ["°C", "%", "m/s", "mm", "hPa"]))
BOUNDS = dict(zip(REGRESSORS, [(-60, 60), (0, 100), (0, 100), (0, 1000), (850, 1100)]))
FORECAST_KEY = "staging/weather_forecast/latest_daily.csv"


def daily_dates(values):
    dates = pd.to_datetime(values, utc=True, errors="raise")
    if dates.isna().any() or not dates.eq(dates.dt.normalize()).all() or dates.duplicated().any():
        raise ValueError("Dates journalières UTC invalides ou dupliquées")
    return dates.dt.tz_localize(None)


def weather_values(frame, regressors=REGRESSORS):
    if not regressors or not set(regressors).issubset(REGRESSORS):
        raise ValueError("Régresseurs météo incompatibles")
    missing = set(regressors) - set(frame.columns)
    if missing:
        raise ValueError(f"Variables météo manquantes : {sorted(missing)}")
    result = frame[regressors].apply(pd.to_numeric, errors="coerce").astype(float)
    for column in regressors:
        lo, hi = BOUNDS[column]
        result[column] = result[column].where(result[column].between(lo, hi))
        coverage = column.rsplit("_", 1)[0] + "_coverage"
        if coverage not in frame:
            raise ValueError(f"Couverture horaire manquante : {coverage}")
        result[column] = result[column].where(pd.to_numeric(frame[coverage], errors="coerce").eq(1))
    return result


def forecast_input(frame, target, now, regressors=REGRESSORS):
    frame = frame.copy()
    frame["ds"] = daily_dates(frame["date"])
    target = pd.Timestamp(target)
    now = pd.Timestamp(now)
    if now.tzinfo is None:
        raise ValueError("Origine de prévision sans fuseau horaire")
    now = now.tz_convert("UTC")
    if target != now.tz_localize(None).normalize() + pd.Timedelta(days=1):
        raise ValueError("La prévision météo doit cibler demain (UTC)")
    selected = frame.loc[frame.ds.eq(target)].copy()
    if len(selected) != 1:
        raise ValueError("Prévision météo absente pour la date cible")
    retrieved = pd.to_datetime(selected["retrieved_at"], utc=True, errors="raise").iloc[0]
    if pd.isna(retrieved) or retrieved > now or now - retrieved > pd.Timedelta(hours=24):
        raise ValueError("Prévisions météo obsolètes ou date de récupération invalide")
    values = weather_values(selected, regressors)
    if not np.isfinite(values.to_numpy()).all():
        raise ValueError("Variables météo manquantes, hors unités attendues ou couverture incomplète")
    return {"ds": target.date().isoformat(), **values.iloc[0].to_dict()}, retrieved.isoformat()
