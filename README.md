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

## MVP local : ETL → Prophet → API → Streamlit

Depuis la racine du dépôt (Python 3.12, `uv` installé) :

```bash
uv venv
uv pip install -r requirements-mvp.txt
export PYTHONPATH="$PWD/src"

# Nettoyer l'export Geod'air local, évaluer, entraîner et publier une version.
.venv/bin/python -m air_quality_prediction.pipeline_prophet
```

Les CSV bruts doivent être présents réellement, pas seulement leurs pointeurs
Git LFS (`git lfs pull` si nécessaire). Cette commande utilise l'export historique
local : elle ne contacte ni Geod'air ni AWS. Elle crée dans
`artifacts/prophet_no2/pipeline/` une version avec dataset, rejets, rapport ETL,
modèle et évaluation. `latest.json` désigne la dernière version réussie.

Pour traiter de nouveaux exports NO₂, passer les fichiers du plus ancien au plus
récent ; le dernier remplace les mesures précédentes aux mêmes station/date :

```bash
.venv/bin/python -m air_quality_prediction.pipeline_prophet --raw \
  data/raw/geodair/no2_paris_a1_01_2015_11_2026.csv /chemin/nouveau_no2.csv
```

Dans un terminal, démarrer l'API :

```bash
export PYTHONPATH="$PWD/src"
.venv/bin/python -m uvicorn air_quality_prediction.api_prophet:app --host 127.0.0.1 --port 8000
```

Dans un autre terminal, démarrer la nouvelle interface :

```bash
.venv/bin/python -m streamlit run dashboard/prophet_app.py
```

Ouvrir http://localhost:8501 et cliquer **Calculer la prévision J+1**.
L'ancien `dashboard/app.py` reste indépendant. `API_URL` permet de changer
l'adresse de l'API ; `PROPHET_PIPELINE_DIR` permet de changer son dossier de modèles.
Redémarrer l'API après une nouvelle exécution du pipeline pour charger le nouveau modèle.

Vérifications manuelles :

```bash
curl http://127.0.0.1:8000/health
curl -X POST http://127.0.0.1:8000/predict
```

- `/health` retourne la version et la date de dernière observation ; documentation
  interactive sur http://127.0.0.1:8000/docs.
- Le bouton Streamlit affiche la même prévision que `/predict`, et l'API la journalise.
- Arrêter l'API puis recharger Streamlit : un message d'indisponibilité doit apparaître.
- L'historique fourni s'arrête au 23 novembre 2026 : la prévision vise le 24 novembre,
  **pas demain**. L'interface signale les données anciennes.

Périmètre : NO₂, quatre stations parisiennes, moyenne des stations par heure puis
moyenne quotidienne. Les jours partiellement couverts sont conservés et leur couverture
figure dans `daily.csv`. Un jour entièrement manquant bloque l'entraînement ; aucune
imputation. Les sept derniers jours servent à un contrôle walk-forward face à la
persistance, pas à une preuve de performance générale. Les données négatives ou invalides
sont rejetées. Les prédictions Prophet restent brutes, sans écrêtage.

Cette étape est locale et manuelle : récupération automatique de nouvelles données,
planification, déploiement AWS et alertes restent à réaliser. Aucun MLflow/Airflow ajouté.

Tests : `PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v`.
