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

## MVP : scripts ETL → S3 → FastAPI / Prophet figé → Streamlit

Le pipeline existant est maintenant utilisable avec `--no2-only` : aucune météo,
aucun réentraînement. Les autres scripts et le dashboard d'expérimentations restent
utilisables. Les anciens modules `pipeline_prophet` et `update_prophet_data` sont
remplacés par les commandes ci-dessous.

### 1. Préparer S3 et le modèle une fois, depuis le poste local

Depuis la racine (Python 3.12) :

```bash
uv pip install -r requirements-mvp.txt
export PYTHONPATH="$PWD/src"
```

Compléter `.env` avec `AIR_QUALITY_BUCKET`, `AWS_DEFAULT_REGION` et `GEODAIR_API_KEY`
(voir `deploy/mvp.env.example`, ne pas écraser le `.env` existant). Configurer l'accès
AWS via le profil SDK habituel ou des variables d'environnement ; ne jamais commiter
les clés. Le bucket doit exister. Si nécessaire, `scripts/init_s3.py` le crée avec
les permissions de création/configuration appropriées.

```bash
# Seulement si l'historique NO₂ n'est pas déjà sur S3 (vrais CSV, pas pointeurs LFS).
.venv/bin/python scripts/upload_historical_data.py --no2-only

# Initialiser les données S3 du MVP à partir de l'historique existant.
.venv/bin/python scripts/run_pipeline.py --no2-only --skip-ingestion

# Récupérer les nouvelles mesures puis transformer, sans entraînement.
.venv/bin/python scripts/run_pipeline.py --no2-only
```

Publier le modèle déjà entraîné : remplacer VERSION par le nom du dossier existant
(indiqué dans `artifacts/prophet_no2/pipeline/latest.json`). Aucun réentraînement :

```bash
.venv/bin/python scripts/publish_prophet.py \
  --model-dir artifacts/prophet_no2/pipeline/VERSION/model
```

Si aucun modèle n'existe, faire **une seule fois** :

```bash
.venv/bin/python scripts/publish_prophet.py --train
```

Les données du MVP sont isolées sous `curated/prophet_no2/` et le modèle sous
`artifacts/prophet_no2/`. Chaque pointeur `latest.json` est publié après ses fichiers.
Le dataset combiné pollution/météo de l'ancien parcours n'est pas écrasé par le MVP.
L'ETL reprend sept jours avant sa dernière mesure et rattrape le retard éventuel.
Une mise à jour sans changement affiche `unchanged`.

### 2. Vérifier en local avec S3

Deux terminaux, depuis la racine :

```bash
PYTHONPATH=src .venv/bin/python -m uvicorn air_quality_prediction.api_prophet:app --port 8000
```

```bash
.venv/bin/python -m streamlit run dashboard/prophet_app.py
```

Ouvrir http://localhost:8501 et cliquer **Calculer la prévision J+1**.
L'API charge le modèle S3 au démarrage et lit les données publiées à chaque requête.

```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/predict
```

Après un nouveau `run_pipeline.py --no2-only`, les données peuvent changer sans
redémarrage de l'API ; `model_version` et `training_end` doivent rester identiques.
Arrêter l'API puis recharger Streamlit doit afficher son indisponibilité.

### 3. Lancer sur EC2 avec Docker

Préparer une instance Ubuntu x86_64 avec [Docker Engine et le plugin Compose](https://docs.docker.com/engine/install/ubuntu/).
Attacher un rôle IAM autorisant les lectures/écritures du bucket (modèle de politique :
`deploy/s3-policy.json`, remplacer `YOUR_BUCKET`). Avec les conteneurs en réseau bridge,
configurer [IMDSv2 avec une limite de sauts de **2**](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-new-instances.html) pour accéder au rôle de l'instance.
Ouvrir TCP 8501 pour l'interface et limiter SSH à votre IP ; l'API reste accessible
sur le réseau Docker et sur `127.0.0.1:8000` de l'hôte.

Copier/cloner le code sur EC2, renseigner `.env` (sans clés AWS si rôle IAM), puis :

```bash
docker compose build
docker compose up -d
```

Ouvrir `http://IP_PUBLIQUE_EC2:8501`. Les données et le modèle doivent avoir été
publiés par l'étape 1 ; pas besoin de transférer l'historique ou les modèles locaux
sur EC2. Pour tester manuellement l'ETL dans Docker :

```bash
docker compose --profile jobs run --rm etl
```

Pour le déclencher quotidiennement, ajouter avec `crontab -e` (adapter le chemin ;
08:00 dans le fuseau du serveur) :

```cron
0 8 * * * /chemin/air-quality-prediction/deploy/update-no2.sh >> /chemin/air-quality-prediction/etl.log 2>&1
```

Le script empêche le chevauchement de deux exécutions. Docker et cron doivent être
actifs au démarrage ; les services ont `restart: unless-stopped`.

**Prophet sans régresseurs utilise la date, pas les nouvelles concentrations.**
L'ETL actualise l'historique et la date cible (dernière observation + un jour).
Les mesures récentes ne changent pas le modèle figé. Les journées partiellement
couvertes sont conservées ; les jours entièrement manquants empêchent la publication.
Les métriques initiales ne mesurent pas la qualité actuelle après déploiement.

Tests sans compte AWS :
`PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v`.
