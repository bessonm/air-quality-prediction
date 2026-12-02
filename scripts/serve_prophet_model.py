"""Démarre le serving natif sur la version explicite du manifeste de déploiement."""
import argparse
import json
import os

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("model", choices=["baseline", "weather"])
parser.add_argument("--manifest", default="/app/deploy/models.json")
args = parser.parse_args()
with open(args.manifest) as file:
    model = json.load(file)[args.model]
uri = f"models:/prophet-no2-{args.model}/{int(model['version'])}"
if model["uri"] != uri:
    raise ValueError("Version de modèle incohérente")
os.execvp("mlflow", ["mlflow", "models", "serve", "-m", uri,
                    "--host", "0.0.0.0", "--port", "5001", "--workers", "1", "--env-manager", "local"])
