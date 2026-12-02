#!/bin/sh
# À appeler depuis cron ; le chemin du dépôt est indépendant du répertoire courant.
set -eu
project_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$project_dir"
# Le verrou hôte reste détenu pendant toute l'exécution du conteneur.
exec flock -n /tmp/air-quality-no2.lock docker compose --profile jobs run --rm etl
