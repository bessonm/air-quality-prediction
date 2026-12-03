"""Prophet NO₂ à J+1 : entraînement local et inférence sans notebook ni AWS."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import prophet
from prophet import Prophet
from prophet.serialize import model_from_json, model_to_json


def prepare_daily(frame: pd.DataFrame, value_column: str = "concentration") -> pd.DataFrame:
    """Valide le contrat quotidien. Aucune interpolation ni imputation implicite."""
    required = {"date", value_column}
    if not required.issubset(frame.columns):
        raise ValueError(f"Colonnes requises : {sorted(required)}")
    dates = pd.to_datetime(frame["date"], errors="coerce", utc=True)
    values = pd.to_numeric(frame[value_column], errors="coerce")
    if dates.isna().any():
        raise ValueError("Dates invalides dans le dataset")
    if not dates.eq(dates.dt.normalize()).all():
        raise ValueError("Le dataset doit contenir des dates journalières à minuit")
    if values.isna().any() or not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("Concentrations manquantes, non finies ou négatives : corriger l'ETL")
    daily = pd.DataFrame({"ds": dates.dt.tz_localize(None), "y": values}).sort_values("ds").reset_index(drop=True)
    if daily["ds"].duplicated().any():
        raise ValueError("Dates dupliquées : une seule concentration par jour est attendue")
    if len(daily) < 30:
        raise ValueError("Au moins 30 jours sont nécessaires")
    if not daily["ds"].diff().iloc[1:].eq(pd.Timedelta(days=1)).all():
        raise ValueError("Jours manquants : corriger l'ETL avant l'entraînement")
    return daily


def fit_model(daily: pd.DataFrame) -> Prophet:
    # Pas d'intervalle non évalué présenté comme une garantie de précision.
    return Prophet(daily_seasonality=False, uncertainty_samples=0).fit(daily)


def predict_next_day(model: Prophet, last_observation: str | None = None) -> dict:
    """Prévoit le jour suivant la dernière observation, pas nécessairement demain."""
    train_end = model.history["ds"].max()
    last_date = pd.Timestamp(last_observation) if last_observation else train_end
    if last_date < train_end:
        raise ValueError("Les données ne doivent pas précéder la fin de l'entraînement")
    target = last_date + pd.Timedelta(days=1)
    prediction = float(model.predict(pd.DataFrame({"ds": [target]}))["yhat"].iloc[0])
    if not np.isfinite(prediction):
        raise ValueError("Prédiction non finie")
    return {
        "pollutant": "NO2",
        "unit": "µg/m³",
        "training_end": train_end.date().isoformat(),
        "last_observation": last_date.date().isoformat(),
        "target_date": target.date().isoformat(),
        "prediction": prediction,
    }


def evaluate(daily: pd.DataFrame, test_days: int) -> tuple[pd.DataFrame, dict]:
    """Walk-forward J+1 : réentraînement à chaque origine, sans observation future."""
    if test_days < 1 or len(daily) - test_days < 30:
        raise ValueError("Prévoir au moins 1 jour de test et 30 jours d'entraînement")
    rows = []
    for position in range(len(daily) - test_days, len(daily)):
        train = daily.iloc[:position]
        forecast = predict_next_day(fit_model(train))
        rows.append({
            "date": forecast["target_date"],
            "observed": float(daily.iloc[position]["y"]),
            "prophet": forecast["prediction"],
            "persistence": float(train.iloc[-1]["y"]),
        })
    predictions = pd.DataFrame(rows)
    scores = {}
    for name in ("prophet", "persistence"):
        errors = predictions[name] - predictions["observed"]
        scores[name] = {"mae": float(errors.abs().mean()), "rmse": float(np.sqrt((errors ** 2).mean()))}
    return predictions, scores


def train(input_path: Path, output_dir: Path, value_column: str, test_days: int) -> dict:
    daily = prepare_daily(pd.read_csv(input_path), value_column)
    if output_dir.exists():
        raise ValueError(f"Le dossier {output_dir} existe déjà ; choisir un nouveau dossier de version")
    predictions, scores = evaluate(daily, test_days)
    # L'évaluation est terminée ; le modèle servi utilise tout l'historique disponible.
    model = fit_model(daily)
    metadata = {
        "model": "Prophet", "pollutant": "NO2", "unit": "µg/m³",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "prophet_version": prophet.__version__, "source": str(input_path.resolve()),
        "value_column": value_column, "rows": len(daily),
        "train_start": daily["ds"].min().date().isoformat(),
        "train_end": daily["ds"].max().date().isoformat(),
        "evaluation": {"protocol": "daily_refit_walk_forward_J+1", "days": test_days,
                       "start": predictions.iloc[0]["date"], "end": predictions.iloc[-1]["date"],
                       "scores": scores},
    }
    output_dir.mkdir(parents=True)
    (output_dir / "model.json").write_text(model_to_json(model), encoding="utf-8")
    (output_dir / "metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    predictions.to_csv(output_dir / "evaluation.csv", index=False)
    (output_dir / "forecast.json").write_text(json.dumps(predict_next_day(model), indent=2, ensure_ascii=False), encoding="utf-8")
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    training = commands.add_parser("train")
    training.add_argument("--input", type=Path, required=True)
    training.add_argument("--output", type=Path, required=True)
    training.add_argument("--value-column", default="concentration")
    training.add_argument("--test-days", type=int, default=7)
    prediction = commands.add_parser("predict")
    prediction.add_argument("--model", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "train":
            result = train(args.input, args.output, args.value_column, args.test_days)
        else:
            model = model_from_json(args.model.read_text(encoding="utf-8"))
            result = predict_next_day(model)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Erreur : {exc}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
