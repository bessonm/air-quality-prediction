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
## Walking Skeleton local et AWS

Les images ETL et Streamlit utilisent des groupes uv indépendants. Démarrage local :

```bash
git lfs pull --include='artifacts/cnn_lstm/forecast/*.csv'
docker compose --profile etl build
docker compose up --wait streamlit
```

Ouvrir <http://localhost:8501>. L'ETL se lance séparément et nécessite un accès S3.
Les procédures, les limites de budget et l'initialisation OIDC sont décrites dans
[le guide de déploiement](docs/deployment.md). Le provisionnement utilise Boto3,
une seule EC2 et le bucket existant. Aucun déploiement AWS automatique sur les PR.
