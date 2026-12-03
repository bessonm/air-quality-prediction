# Documentation

La documentation du projet utilise [Zensical](https://zensical.org/).

La documentation est accessible à l'adresse : [bessonm.github.io/air-quality-prediction](https://bessonm.github.io/air-quality-prediction/).

Pour voir des exemples de syntaxes en markdown et Zensical:
- [toolbox](docs/toolbox.md)
- preview [http://localhost:8000/toolbox/](http://localhost:8000/toolbox/)

## Pour lancer la documentation en local
- Installer les dépendances :
```bash
uv sync --locked --group dev
 ```

- Puis démarrer en local :
```bash
uv run --locked zensical serve
```

### Pour générer le site statique dans dossier `site/`
```bash
uv run --locked zensical build --strict
```

# Presentation

- La présentation utilise [Marp](https://marp.app/).
- Présentation publiée après déploiement : [Presentation Toolbox](https://bessonm.github.io/air-quality-prediction/slides/).

## Pour lancer la présentation en local

```bash
npm ci
npm run slides:dev
```
## Convertir en pdf

```bash
npm ci
npm run slides:pdf
```

## Modifier et ajouter des diapositives

- Modifier `slides/index.md`, le seul fichier converti par les commandes de build.
- Séparer les diapositives par une ligne `---`, après le front matter YAML initial.
- Placer les illustrations dans `slides/assets/` et utiliser `assets/nom.svg`.
  Les chemins restent relatifs sous `/air-quality-prediction/slides/`.
- Le Markdown standard fournit titres, listes, liens, tableaux et blocs de code.
  Les directives Marp fournissent thème, pagination, fonds et disposition d’images.
- Les listes avec `-` sont statiques ; celles avec `*` sont révélées progressivement
  dans le lecteur HTML **Bespoke**. Cette interactivité ne s’applique pas à un PDF.
- Écrire les mathématiques entre `$…$` ou `$$…$$`. Le moteur MathJax fourni par
  Marp produit des SVG intégrés à la compilation, sans CDN nécessaire à la lecture.
- Ajouter une note orateur dans un commentaire `<!-- Note pour la présentation. -->`.
  Ces notes sont incluses dans le HTML public.

## Personnaliser le thème

`themes/aifs.css` déclare `/* @theme aifs */` et importe le thème Marp `default`.
`.marprc.yml` l’enregistre ; le front matter sélectionne `theme: aifs` et `size: 16:9`.
Modifier les variables de couleur, les espacements ou les polices système dans
ce CSS. Aucune police distante n’est utilisée, et les accents français sont pris en charge.

Les classes `cover`, `section` et `features` permettent des variantes locales :

```markdown
<!-- _class: section -->
<!-- _backgroundColor: "#10243a" -->
```

Le préfixe `_` limite une directive à la diapositive courante. Sans ce préfixe,
une directive locale comme `class` se transmet aux suivantes.
Pour une image partagée avec le texte : `![bg right:42% 85%](assets/city.svg)`.
Pour une image dans le flux : `![w:1080 Description](assets/pipeline.svg)`.
Les diagrammes sont des SVG locaux ; aucun moteur Mermaid n’est ajouté.

## Build local

```bash
npm run slides:build
```

Produit `dist/slides/index.html` et copie les SVG dans `dist/slides/assets/`.
Ouvrir le HTML dans un navigateur, ou servir le dossier avec
`python -m http.server 8000 --directory dist` puis ouvrir
<http://localhost:8000/slides/>.

## Build documentation & présentation
```bash
source .venv/bin/activate
npm run site:build # == `zensical build --clean --strict` + `slides:publish`
python -m http.server 8000 --directory site
```

## Références

- [Marp CLI : commandes, lecteur Bespoke et thèmes](https://github.com/marp-team/marp-cli)
- [Directives Marpit](https://marpit.marp.app/directives)
- [Images et compositions](https://marpit.marp.app/image-syntax)
- [Écrire un thème](https://marpit.marp.app/theme-css)

# Bootstrap du projet

#### Quickstart avec direnv
```bash
git clone https://github.com/bessonm/air-quality-prediction.git
cd air-quality-prediction
git lfs pull
direnv allow
nano .env
aws configure --profile air-quality    
aws sts get-caller-identity
```
```bash
python scripts/init_s3.py
zensical serve
mlflow --version
```

## 1. Infrastructure AWS

### Configuration EC2

| Ressource | Configuration |
| --- | --- |
| Région | eu-west-3 (Paris) |
| Instance | t3.small — 2 vCPU / 2 Gio RAM |
| OS | Ubuntu x86_64 |
| Stockage EBS | 30 Gio recommandés |
| Swap | 2 Gio recommandés |
| IAM | Rôle EC2 avec accès au bucket S3 |
| IMDSv2 | Hop limit = 2 |

Security Group :

- TCP 22 : SSH, limité à une IP
- TCP 8501 : interface Streamlit
- FastAPI et MLflow ne sont pas exposés publiquement

Associer à l'instance un rôle IAM utilisant la politique `deploy/s3-policy.json`

## 2. Initialisation du projet — local

Prérequis : api key Geod'air

```bash
git clone https://github.com/bessonm/air-quality-prediction.git
cd air-quality-prediction

git lfs pull

uv venv --python 3.12
source .venv/bin/activate

uv pip install -r requirements-mlflow.txt

export PYTHONPATH="$PWD/src"

aws configure --profile air-quality
export AWS_PROFILE=air-quality

aws sts get-caller-identity
```

Configurer les variables d'environnement :

```bash
cp deploy/mvp.env.example .env && nano .env
```

```dotenv
AWS_DEFAULT_REGION=eu-west-3
AIR_QUALITY_BUCKET=<nom-du-bucket>
GEODAIR_API_KEY=<cle-api>
```

## 3. Initialisation des données — local

Créer le bucket S3 et initialiser le Data Lake :

```bash
python scripts/init_s3.py
```

Charger les données historiques Geod'air et Météo-France :

```bash
python scripts/upload_historical_data.py
```

Collecter les prévisions météorologiques et préparer le dataset historique fusionné :

```bash
python scripts/ingest_openmeteo.py
python scripts/run_pipeline.py --skip-ingestion
```

Initialiser le dataset NO₂ dédié au MVP :

```bash
python scripts/run_pipeline.py --no2-only --skip-ingestion
```

Actualiser les données de production :

```bash
python scripts/run_pipeline.py --daily
```

## 4. Préparation de EC2

```bash
ssh -i ~/.ssh/cle.pem ubuntu@IP_EC2
```

cf. https://docs.docker.com/engine/install/ubuntu/

```bash
sudo apt update
sudo apt install -y git

sudo usermod -aG docker "$USER"

sudo systemctl enable --now docker
```
- Se déconnecter puis se reconnecter pour appliquer les nouvelles permissions

Check des ressources :

```bash
free -h
df -h
swapon --show
docker compose version
```

Configurer un swap si besoin :

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile

echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Cloner le projet sans télécharger les fichiers historiques :

```bash
GIT_LFS_SKIP_SMUDGE=1 git clone https://github.com/bessonm/air-quality-prediction.git
cd air-quality-prediction
```

Configurer l'environnement :

```bash
cp deploy/mvp.env.example .env
nano .env
```

```dotenv
AWS_DEFAULT_REGION=eu-west-3
AIR_QUALITY_BUCKET=<bucket-name>
GEODAIR_API_KEY=<api-key>
COMPOSE_FILE=compose.yaml:compose.mlflow.yaml
```

L'accès AWS utilise le rôle IAM de l'instance.
Aucune clé AWS ne doit être renseignée sur EC2.

## 5. Démarrage de MLflow — EC2

```bash
docker compose config --quiet
docker compose up -d --build mlflow
docker compose ps

curl http://127.0.0.1:5000/health
```

## 6. Entraînement et publication — Poste local

Ouvrir un tunnel SSH vers MLflow dans un terminal dédié :

```bash
ssh -i ~/.ssh/cle.pem -N -L 5000:127.0.0.1:5000 ubuntu@IP_EC2
```

MLflow UI : http://localhost:5000

Dans un second terminal :

```bash
source .venv/bin/activate && export AWS_PROFILE=air-quality && export PYTHONPATH="$PWD/src"
```

Entraîner, évaluer et enregistrer les deux modèles à partir du dataset historique fusionné présent dans S3 :

```bash
python scripts/train_prophet_models.py \
    --s3-key curated/daily/air_quality.csv \
    --train-start 2015-01-01 \
    --train-end 2025-11-23 \
    --test-start 2025-11-24 \
    --test-end 2026-11-23 \
    --tracking-uri http://127.0.0.1:5000 \
    --output artifacts/prophet_mlflow_aws \
    --publish
```

Consulter les résultats :

```bash
cat artifacts/prophet_mlflow_aws/comparison.csv

python -m json.tool artifacts/prophet_mlflow_aws/models.json
```

Transférer le manifeste des modèles sur EC2 :

```bash
scp -i ~/.ssh/cle.pem artifacts/prophet_mlflow_aws/models.json ubuntu@IP_EC2:~/air-quality-prediction/deploy/models.json
```

## 7. Déploiement des modèles et de l'application — EC2

```bash
docker compose up -d --build serving-baseline serving-weather

docker compose ps

docker compose logs --tail=50 serving-baseline
docker compose logs --tail=50 serving-weather
```

Démarrer FastAPI et Streamlit :

```bash
docker compose up -d --build api streamlit

docker compose ps
docker stats --no-stream
```

Vérifier le fonctionnement de l'API :

```bash
curl -s http://127.0.0.1:8000/health | python3 -m json.tool

curl -s -X POST "http://127.0.0.1:8000/predict?tomorrow=true" | python3 -m json.tool

curl -s -X POST http://127.0.0.1:8000/predict/weather | python3 -m json.tool
```

Application : `http://IP_EC2:8501`

## 8. Automatisation de l'ETL — EC2

Tester manuellement le pipeline quotidien :

```bash
docker compose --profile jobs run --rm etl
```

Configurer cron :

```bash
mkdir -p ~/logs && chmod +x deploy/update-no2.sh
crontab -e
```

Ajouter :

```cron
0 8 * * * /home/ubuntu/air-quality-prediction/deploy/update-no2.sh >> /home/ubuntu/logs/etl-cron.log 2>&1
```

Vérifier la configuration :

```bash
crontab -l
sudo systemctl enable --now cron
```

Le pipeline actualise les observations NO₂ et les prévisions Open-Meteo sans réentraîner les modèles.

## 9. Exploitation

```bash
# État des services
docker compose ps

# Consommation des ressources
docker stats --no-stream

# Journaux applicatifs
docker compose logs -f api

# Journaux MLflow
docker compose logs -f mlflow

# Journaux du cron
tail -f ~/logs/etl-cron.log

# Exécution manuelle de l'ETL
docker compose --profile jobs run --rm etl

# Redémarrage des services
docker compose restart

# Arrêt des services
docker compose down
```

!!! warning
    Ne pas utiliser `docker compose down -v` pour conserver le volume contenant la base SQLite de MLflow
