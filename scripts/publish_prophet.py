"""Publie un Prophet existant sur S3, ou l'entraîne une fois sur le dataset S3."""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from prophet.serialize import model_from_json
from air_quality_prediction.models.prophet_baseline import train, predict_next_day
from air_quality_prediction.mvp_s3 import MODEL_POINTER, load_data
from air_quality_prediction.storage import get_store


def publish(store, model_dir):
    model_bytes = (model_dir / "model.json").read_bytes()
    metadata = json.loads((model_dir / "metadata.json").read_text())
    model = model_from_json(model_bytes.decode())
    forecast = predict_next_day(model)
    if forecast["training_end"] != metadata["train_end"] or metadata["pollutant"] != "NO2":
        raise ValueError("Métadonnées incompatibles avec le modèle")
    version = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    prefix = f"artifacts/prophet_no2/{version}"
    store.write_bytes(f"{prefix}/model.json", model_bytes, "application/json")
    # Le chemin local utilisé lors de l'entraînement n'est pas nécessaire au service.
    metadata.pop("source", None)
    store.write_json(metadata, f"{prefix}/metadata.json")
    store.write_json({"version": version, "model_key": f"{prefix}/model.json", "metadata_key": f"{prefix}/metadata.json"}, MODEL_POINTER)
    return version


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--model-dir", type=Path, help="Dossier existant contenant model.json et metadata.json")
    source.add_argument("--train", action="store_true", help="Entraînement initial explicite, jamais appelé par l'ETL")
    args = parser.parse_args()
    store = get_store()
    if args.model_dir:
        print("Modèle publié :", publish(store, args.model_dir))
    else:
        daily, _, _ = load_data(store)
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            daily.to_csv(directory / "daily.csv", index=False)
            train(directory / "daily.csv", directory / "model", "concentration", 7)
            print("Modèle publié :", publish(store, directory / "model"))
