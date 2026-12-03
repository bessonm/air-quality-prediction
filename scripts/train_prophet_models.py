"""Entraînement local explicite ; deux versions MLflow, aucun déploiement automatique."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import mlflow
import mlflow.prophet
from mlflow.models import infer_signature
import pandas as pd

from air_quality_prediction.models.prophet_weather import (
    LIMITATIONS, PARAMETERS, PROTOCOL, prepare_dataset, temporal_split, train_evaluate,
)
from air_quality_prediction.weather import REGRESSORS, UNITS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="CSV quotidien fusionné ; sinon lecture S3")
    parser.add_argument("--s3-key", default="curated/daily/air_quality.csv")
    parser.add_argument("--target-column", default="no2_value")
    parser.add_argument("--regressors", nargs="+", choices=REGRESSORS, default=REGRESSORS)
    parser.add_argument("--train-start")
    parser.add_argument("--train-end")
    parser.add_argument("--test-start")
    parser.add_argument("--test-end")
    parser.add_argument("--output", type=Path, default=Path("artifacts/prophet_mlflow"))
    parser.add_argument("--tracking-uri", default=os.getenv("MLFLOW_TRACKING_URI"))
    parser.add_argument("--publish", action="store_true", help="Autorise le tracking distant et exige des artefacts S3")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    uri = args.tracking_uri or f"sqlite:///{args.output.resolve()}/mlflow.db"
    if uri.startswith(("http://", "https://")) and not args.publish:
        parser.error("Le tracking distant nécessite --publish (écritures Registry et artefacts)")
    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment("air-quality-no2-j1")
    experiment = mlflow.get_experiment_by_name("air-quality-no2-j1")
    if args.publish and not experiment.artifact_location.startswith("s3://"):
        parser.error("Configurer le serveur avec --no-serve-artifacts --default-artifact-root s3://BUCKET/mlflow")
    if args.input:
        body = args.input.read_bytes()
        source = str(args.input.resolve())
    else:
        from air_quality_prediction.storage import get_store
        store = get_store()
        body = store.read_bytes(args.s3_key)
        source = f"s3://{store.bucket}/{args.s3_key}"
    daily, quality = prepare_dataset(pd.read_csv(io.BytesIO(body)), args.regressors, args.target_column)
    test_end = args.test_end or daily.ds.max().date().isoformat()
    test_start = args.test_start or (pd.Timestamp(test_end) - pd.Timedelta(days=364)).date().isoformat()
    train_end = args.train_end or (pd.Timestamp(test_start) - pd.Timedelta(days=1)).date().isoformat()
    train_start = args.train_start or daily.ds.min().date().isoformat()
    train, test = temporal_split(daily, train_start, train_end, test_start, test_end)
    models, predictions, scores = train_evaluate(train, test, args.regressors)
    predictions.to_csv(args.output / "evaluation.csv", index=False)
    scores.to_csv(args.output / "comparison.csv")
    git = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True)
    dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True)
    manifest = {}
    for name, model in models.items():
        regressors = args.regressors if name == "weather" else []
        registered_name = f"prophet-no2-{name}"
        metadata = {
            "model": registered_name, "pollutant": "NO2", "unit": "µg/m³",
            "train_start": train.ds.min().date().isoformat(), "train_end": train.ds.max().date().isoformat(),
            "regressors": regressors, "weather_units": {r: UNITS[r] for r in regressors},
            "source": source, "data_sha256": hashlib.sha256(body).hexdigest(), "quality": quality,
            "sources": ["Geod'air", "Météo-France / Paris-Montsouris 75114001"],
            "git_commit": git.stdout.strip(), "git_dirty": bool(dirty.stdout.strip()),
            "evaluation": {"protocol": PROTOCOL, "limitations": LIMITATIONS,
                           "start": test.ds.min().date().isoformat(), "end": test.ds.max().date().isoformat(),
                           "days": len(test), "scores": scores[["mae", "rmse", "n_observations"]].T.to_dict()},
        }
        with mlflow.start_run(run_name=registered_name) as run:
            mlflow.log_params({**PARAMETERS, "model": registered_name, "regressors": json.dumps(regressors),
                               "train_start": metadata["train_start"], "train_end": metadata["train_end"],
                               "test_start": test_start, "test_end": test_end, "seed": 42})
            mlflow.set_tags({"protocol": PROTOCOL, "limitations": LIMITATIONS,
                             "git_commit": metadata["git_commit"], "git_dirty": metadata["git_dirty"],
                             "data_sha256": metadata["data_sha256"], "source": source})
            mlflow.log_metrics({k: float(v) for k, v in scores.loc[name].items() if pd.notna(v)})
            mlflow.log_dict(metadata, "metadata.json")
            mlflow.log_artifact(str(args.output / "comparison.csv"))
            mlflow.log_artifact(str(args.output / "evaluation.csv"))
            example = test[["ds", *regressors]].head(2).copy()
            example["ds"] = example.ds.dt.strftime("%Y-%m-%d")
            info = mlflow.prophet.log_model(
                model, name="model", registered_model_name=registered_name,
                signature=infer_signature(example, model.predict(example)), input_example=example,
                pip_requirements=["prophet==1.5.0", "pandas==3.1.2", "numpy==2.5.5", "mlflow==3.18.0"],
                metadata=metadata,
            )
            version = str(info.registered_model_version)
            model_uri = f"models:/{registered_name}/{version}"
            # Vérification réelle du flavor et de la signature, sans fit.
            reloaded = mlflow.pyfunc.load_model(model_uri)
            pd.testing.assert_series_equal(reloaded.predict(example)["yhat"], model.predict(example)["yhat"])
            manifest[name] = {"name": registered_name, "version": version, "uri": model_uri,
                              "run_id": run.info.run_id, "metadata": metadata}
    (args.output / "models.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    print(scores.to_string())
    print(f"Versions explicites : {args.output / 'models.json'}")
    print(LIMITATIONS)


if __name__ == "__main__":
    main()
