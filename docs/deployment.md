# Walking Skeleton AirRoute

## Existant réutilisé

Le pipeline `scripts/run_pipeline.py` enchaîne les clients Geod'air, Météo-France
et Open-Meteo, les transformations pandas et la validation. Le module `storage`
utilise boto3 et `AIR_QUALITY_BUCKET`. Le script `init_s3.py` initialise le lac.
Streamlit lit quatre CSV de prévisions dans `artifacts/cnn_lstm/forecast/` ; cette
première livraison ne relie pas encore le dashboard aux résultats de l'ETL.
Aucun entraînement ni service d'inférence n'est ajouté.

## Essai local sans AWS

Prérequis : Docker avec Compose, uv et Git LFS. Depuis la racine du dépôt :

```bash
git lfs pull --include='artifacts/cnn_lstm/forecast/*.csv'
docker compose --profile etl build
bash scripts/test_images.sh
docker compose up --wait streamlit
```

Ouvrir <http://localhost:8501>, puis arrêter avec `docker compose down`.
Le script de vérification lance les conteneurs avec le réseau désactivé :
affichage Streamlit, contrôle de santé HTTP et aide de l'ETL. Aucun accès AWS.

Les groupes uv `etl`, `dashboard`, `ops` et `test` isolent les dépendances de chaque
usage. Les dépendances racines des expérimentations restent disponibles avec
`uv sync`. Les images utilisent `uv sync --locked --only-group …` et n'installent
pas les bibliothèques de modélisation. `pyproject.toml` et `uv.lock` sont les
sources de vérité ; aucun fichier requirements séparé n'est nécessaire.

```bash
uv run --locked --only-group test pytest tests/deployment -q
```

## ETL local avec accès AWS explicite

Une véritable exécution nécessite des identifiants AWS temporaires ayant accès
au bucket et une clé Geod'air. Elle fait des appels facturables et écrit dans S3.
Après validation du compte et du budget, exporter dans le shell
`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`,
`AWS_DEFAULT_REGION`, `AIR_QUALITY_BUCKET` et `GEODAIR_API_KEY`.
Ne pas inscrire leurs valeurs dans les commandes suivies par Git.

```bash
docker compose --profile etl run --rm etl
# Rejouer uniquement les transformations et la validation :
docker compose --profile etl run --rm etl --skip-ingestion
```

L'ETL termine avec son code de retour ; il n'est pas redémarré automatiquement.
Ses rapports et logs sont publiés dans S3 par le pipeline existant. Les fichiers
locaux temporaires disparaissent avec le conteneur. Les images ne contiennent
ni `.env`, ni clés AWS, ni données brutes, ni checkpoints de modèles. Seuls les
quatre CSV nécessaires à la démonstration Streamlit sont embarqués.
