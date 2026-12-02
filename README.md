# Air quality prediction project

This project aims to evaluate if and how weather forecasts can help improve the prediction of air pollution compared to using only historical pollution data.

| Dossier | Responsabilité |
|--------|--------|
| `app/` | Application Streamlit pour présenter les résultats |
| `data/` | Données extraites |
| `docs/` | Documentation technique du projet|
| `notebooks/` | Explorer, expérimenter, comprendre et valider des hypothèses |
| `src/` | Classes et fonctions réutilisables (ex. client api geod'air)|

## Contexte

Pour comprendre la pollution de l'air et ses impacts : https://www.ecologie.gouv.fr/politiques-publiques/polluants-lair-situation-impacts-encadrement

Pour comprendre la réglementation: https://www.geodair.fr/reglementation

## Documentation

La documentation est accessible à l'adresse : [bessonm.github.io/air-quality-prediction](https://bessonm.github.io/air-quality-prediction/).

## MVP Prophet NO₂ — première étape locale

Le MVP retient un Prophet sans météo, à J+1. Le modèle sert d'abord à construire
la chaîne ETL → modèle → API → Streamlit ; sa supériorité sur la persistance
n'est pas acquise. Les expérimentations CNN-LSTM restent disponibles.

Depuis la racine, après installation des dépendances avec `uv sync --locked` :

```bash
uv run --locked python -m air_quality_prediction.models.prophet_baseline train \
  --input data/processed/no2_daily.csv \
  --output artifacts/prophet_no2/initial \
  --test-days 7

uv run --locked python -m air_quality_prediction.models.prophet_baseline predict \
  --model artifacts/prophet_no2/initial/model.json
```

Choisir un nouveau dossier de sortie pour chaque entraînement : une version
existante n'est jamais écrasée. Le dossier contient `model.json`, `metadata.json`,
`evaluation.csv` et `forecast.json`. Ces fichiers générés restent locaux.

Le CSV d'entrée doit contenir `date,concentration`, avec une seule ligne par jour,
sans trou, valeur manquante ou concentration négative. Un export CSV de
`curated/daily/pollution.csv` produit par l'ETL existant peut être utilisé avec
`--value-column no2_value`. Le module ne télécharge pas lui-même les données et
n'exige pas d'accès AWS. Les dates correspondent aux jours déjà agrégés par l'ETL ;
aucun changement de fuseau métier ou nouvelle agrégation n'est réalisé ici.

L'évaluation prédit chaque jour de test avec seulement les observations
antérieures et réentraîne à chaque origine. La persistance utilise la veille.
Le modèle final est ensuite entraîné sur tout le dataset. Sept jours constituent
un contrôle de fonctionnement, pas un benchmark représentatif ; augmenter
`--test-days` pour une évaluation plus longue (un entraînement par jour de test).
La sortie conserve les prédictions brutes, sans écrêtage ni intervalle d'incertitude.

**La prévision commence après la dernière observation, pas après la date du jour.**
Le CSV local actuel s'arrête au 23 novembre 2026 : il produit une prévision pour
le 24 novembre 2026. Une source actualisée est nécessaire pour prévoir demain.

Tests :

```bash
uv run --locked python -m unittest discover -s tests -v
```

Prochaines étapes : brancher l'ETL pollution actualisé, exposer la prédiction via
FastAPI, adapter Streamlit, puis déployer et planifier sur EC2. Cette première
étape n'ajoute ni MLflow ni Airflow. Le suivi MLflow demandé au jour 5 du Demo Day
reste un écart explicite si l'objectif devient la conformité complète au cours.
