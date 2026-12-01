# Essai de bout en bout sur AWS

Le MVP entraîne **Prophet + XGBoost pour NO₂ et PM2.5**, versionne les deux
modèles dans MLflow, puis les déploie dans Streamlit. Le bouton « Calculer la
prévision J+1 » exécute le modèle chargé : les prédictions ne sont plus embarquées
dans l’image. Le périmètre est une moyenne journalière des stations parisiennes,
sans variables météo dans le modèle, comme dans le notebook 003.

## Parcours complet

`bootstrap.yml` enchaîne :

1. Tests Python, construction des images ETL et Streamlit, tests des conteneurs.
2. Publication GHCR avec des références immuables `@sha256:…`.
3. Création/réutilisation du bucket privé S3, du réseau, du rôle EC2 et de l’instance.
4. Import dans S3 de l’historique Geod’air et Météo-France suivi par Git LFS.
5. Collecte des nouvelles données Geod’air, Météo-France et Open-Meteo,
   transformations `raw` → `staging` → `curated`, puis validation des données.
6. Entraînement, évaluation et enregistrement des deux modèles dans MLflow.
7. Publication d’un manifeste immuable réunissant les versions des deux modèles.
8. Téléchargement de cette release sur EC2, test d’inférence des deux modèles,
   déploiement Streamlit et contrôle de santé HTTP depuis GitHub Actions.

L’ETL et l’entraînement tournent **dans Docker sur le runner GitHub Actions**.
EC2 héberge uniquement Streamlit et son inférence. Cela évite de dimensionner
l’instance pour l’import de plusieurs années de données ou de maintenir un serveur
MLflow accessible en permanence. Les images ne contiennent ni données, ni modèles,
ni secrets. Les données de prévision sont téléchargées avec la release depuis S3,
puis montées en lecture seule dans Streamlit.

## Avant le premier essai : bootstrap du compte vierge

Cette configuration initiale nécessite une session administrateur AWS temporaire
(par exemple SSO). Aucun identifiant AWS permanent n’est enregistré dans GitHub.
Les scripts du dépôt ne peuvent pas créer leur propre relation de confiance OIDC
avant de disposer d’une identité autorisée dans le compte.

Les crédits disponibles doivent être vérifiés dans Billing. EC2, EBS, IPv4, S3,
transferts et minutes GitHub Actions peuvent être facturés. Les valeurs proposées
sont **t3.small, 2 Gio de RAM, 20 Gio EBS gp3 chiffrés**, CPU standard. Il ne s’agit
pas d’une garantie de gratuité. Un arrêt conserve le disque ; une destruction
conserve S3 et les données MLflow. Aucun dimensionnement automatique n’est effectué.

### 1. Choisir les paramètres et générer les politiques

Depuis le dépôt, avec Python 3.12 et uv :

```bash
export AWS_ACCOUNT_ID=123456789012
export AWS_DEFAULT_REGION=eu-west-3
export AWS_PROJECT=aifs-project
export AIR_QUALITY_BUCKET=nom-globalement-unique-du-bucket
export AIFS_NAME="$AWS_PROJECT-$AWS_DEFAULT_REGION"

uv run --locked --only-group ops python scripts/render_iam.py \
  --account "$AWS_ACCOUNT_ID" --region "$AWS_DEFAULT_REGION" \
  --project "$AWS_PROJECT" --bucket "$AIR_QUALITY_BUCKET" \
  --instance-type t3.small \
  --subject 'repo:bessonm/air-quality-prediction:environment:aws-skeleton'
```

La génération dans `/tmp/aifs-iam` est hors ligne. Adapter le compte, le dépôt et
le `sub` OIDC exact si l’organisation utilise une personnalisation du sujet.
Les politiques limitent les mutations au projet et au bucket configuré :

| Document | Usage |
|----------|-------|
| `trust.json` | Confiance OIDC limitée au dépôt et à l’environnement `aws-skeleton`. |
| `instance-boundary.json` | Plafond du rôle EC2 : préfixes S3, SSM et clé Geod’air. |
| `infra-policy.json` | Provisionnement des ressources taguées ; création du seul bucket configuré dans la région choisie. |
| `pipeline-policy.json` | Lecture/écriture des préfixes de données et modèles, lecture du paramètre Geod’air. Aucun IAM ni suppression S3. |
| `deploy-policy.json` | Commandes SSM sur les seules instances du projet. |
| `viewer-policy.json` | Tunnel SSM facultatif de diagnostic. |

Le chiffrement S3 existant est conservé. Pour un bucket utilisant une clé KMS
client, compléter les politiques avec cette clé précise avant utilisation.

### 2. Créer OIDC, la boundary et les trois rôles GitHub

Réutiliser le fournisseur OIDC s’il existe déjà. **S’il est absent uniquement** :

```bash
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com
```

Première installation :

```bash
aws iam create-policy --policy-name "$AIFS_NAME-boundary" \
  --policy-document file:///tmp/aifs-iam/instance-boundary.json

for component in infra pipeline deploy; do
  aws iam create-role --role-name "$AIFS_NAME-github-$component" \
    --max-session-duration 10800 \
    --assume-role-policy-document file:///tmp/aifs-iam/trust.json
  aws iam put-role-policy --role-name "$AIFS_NAME-github-$component" \
    --policy-name "aifs-$component" \
    --policy-document "file:///tmp/aifs-iam/$component-policy.json"
done
```

Si les rôles existent, utiliser seulement `put-role-policy` pour mettre à jour
leurs politiques ; ajuster leur durée maximale de session si nécessaire. Pour
une ancienne installation en `t3.micro`, l’action `up` refuse un changement
implicite de type : détruire le calcul puis recréer avec le type explicitement
choisi et la politique IAM correspondante. S3 reste conservé.

### 3. Enregistrer la clé Geod’air

Dans Parameter Store, créer un paramètre **Standard / SecureString** nommé
`/aifs-project/geodair-api-key` (adapter au projet), avec la clé AWS gérée
`alias/aws/ssm`. Le workflow lit ce paramètre au moment de la collecte et passe
la valeur par l’environnement du conteneur. Ne pas la placer dans Git ou dans
les paramètres du workflow. Un traitement avec `skip_ingestion` n’en a pas besoin.

### 4. Configurer GitHub

Créer l’environnement **aws-skeleton** dans Settings → Environments et autoriser
la branche **feat/dockerization**, puis `main` quand elle sera prête. Ajouter un
reviewer si le plan GitHub permet cette protection. Les workflows de PR testent
et publient des images candidates ; ils ne reçoivent pas de jeton OIDC AWS.

Configurer les variables de cet environnement :

| Variable | Valeur |
|----------|--------|
| `AWS_REGION` | `eu-west-3` ou la région choisie. |
| `AWS_PROJECT` | `aifs-project` ou le projet choisi, constant sur tout le cycle. |
| `AIR_QUALITY_BUCKET` | Nom globalement unique du bucket à créer ou à réutiliser. |
| `AWS_INSTANCE_TYPE` | `t3.small`, cohérent avec la politique IAM générée. |
| `AWS_INFRA_ROLE_ARN` | `arn:aws:iam::<compte>:role/<projet>-<région>-github-infra`. |
| `AWS_PIPELINE_ROLE_ARN` | `arn:aws:iam::<compte>:role/<projet>-<région>-github-pipeline`. |
| `AWS_DEPLOY_ROLE_ARN` | `arn:aws:iam::<compte>:role/<projet>-<région>-github-deploy`. |

Le compte GitHub doit pouvoir télécharger les objets Git LFS de l’historique.
L’import échoue explicitement si les fichiers ne sont que des pointeurs LFS.

## Tester sur la branche avant le merge

GitHub exige la présence d’un workflow `workflow_dispatch` sur la branche par
défaut pour son déclenchement manuel. Pour le premier essai, `bootstrap.yml`
écoute donc **push sur `feat/dockerization`**. Aucun merge dans `main` n’est requis.
Voir les [règles de déclenchement GitHub](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow).

1. Pousser les modifications sur `feat/dockerization`. Par défaut, le workflow
   teste, construit et publie les images ; le job AWS est ignoré.
2. Dans les paramètres des packages GHCR, rendre publics
   `air-quality-prediction-etl` et `air-quality-prediction-streamlit`. EC2 les
   télécharge sans token de registre. Les images contiennent seulement du code
   et des dépendances.
3. Une fois le bootstrap AWS/GitHub terminé et les frais acceptés, définir la
   variable **du dépôt** `AWS_E2E_ENABLED=true` dans Settings → Secrets and variables
   → Actions → Variables. Cette variable vaut autorisation explicite de lancer
   les opérations AWS à chaque push de cette branche. Elle doit être au niveau
   dépôt pour être disponible dans la condition du job.
4. Pousser un nouveau commit, éventuellement un commit vide :

   ```bash
   git commit --allow-empty -m "ci: run end-to-end AWS trial"
   git push origin feat/dockerization
   ```

5. Suivre « End-to-end AWS trial ». Son résumé fournit l’identifiant de release
   et l’URL `http://<IP-publique>:8501`. Dans Streamlit, sélectionner chaque
   polluant et cliquer « Calculer la prévision J+1 ».
6. Remettre `AWS_E2E_ENABLED=false` après l’essai pour éviter un nouvel essai
   complet à chaque push. Arrêter ou détruire EC2 après la démonstration.

Tous les workflows qui manipulent AWS partagent une concurrence unique. Une
annulation GitHub ne garantit pas l’arrêt immédiat d’une commande SSM. En cas
d’échec, les ressources restent inspectables ; elles ne sont pas détruites
automatiquement pendant une démonstration. Ne pas lancer deux entraînements
locaux en parallèle du workflow : la base MLflow utilise un écrivain unique.

## Modèles, évaluation et versionnement

Le code `src/air_quality_prediction/mlops/hybrid.py` reprend les variables du
notebook 003 : J−1, J−2, moyenne des sept jours précédents, jour de semaine, mois
et résidu précédent. XGBoost utilise 300 arbres, profondeur 3, learning rate
0,05, une graine fixe et un thread. Prophet est entraîné sur le passé et fournit
ses résidus **hors échantillon** par fenêtres chronologiques de 365 jours, après
730 jours de chauffe. Aucune interpolation utilisant le futur n’est effectuée.

Les 90 derniers jours constituent le test J+1. Le modèle d’évaluation n’est pas
réentraîné sur ce test ; les lags observés deviennent disponibles au fil des jours.
MAE, RMSE et scores de persistance sont enregistrés. Le modèle final est ensuite
réentraîné sur l’ensemble de l’historique. Une couverture insuffisante ou l’absence
de sept observations journalières consécutives à la fin provoque un échec.
La journée en cours est exclue, car ses mesures pourraient être incomplètes.

Les scores sont recalculés ; le classement du notebook n’est pas une garantie
sur les nouvelles données. Ce MVP vérifie le fonctionnement et la traçabilité,
**sans promotion automatique conditionnée à battre la persistance**. L’interface
expose les métriques et signale les données anciennes. La prévision concerne le
lendemain de la dernière observation, pas nécessairement demain.

MLflow utilise un backend SQLite pendant le job et S3 pour ses artefacts :

| Préfixe S3 | Contenu |
|------------|---------|
| `artifacts/datasets/<sha256>.csv` | Snapshot exact du dataset utilisé. |
| `artifacts/mlflow/` | Modèles MLflow avec code et artefacts Prophet/XGBoost JSON. |
| `metadata/mlflow/registry.db` | Dernier snapshot cohérent du tracking et Model Registry. |
| `metadata/mlflow/snapshots/<release>.db` | Sauvegarde de la base pour chaque tentative d’entraînement. |
| `artifacts/releases/<release>.json` | Versions NO₂/PM2.5, runs, source des modèles, métriques, commit, hash dataset et historique d’inférence. |

Les noms du registre sont `airroute-no2-prophet-xgboost` et
`airroute-pm25-prophet-xgboost`. Un nouveau manifeste est publié seulement après
le rechargement et une prédiction des deux modèles. Le déploiement utilise son
ID immuable, jamais un alias mutable `latest`. Les dépendances de l’image sont
verrouillées dans `uv.lock`. Le commit vient de l’image construite, et son digest
est enregistré dans le manifeste : le déploiement refuse un autre digest.

Le packaging suit les [modèles Python MLflow](https://mlflow.org/docs/latest/ml/model/python_model/).
Aucun serveur MLflow public n’est nécessaire. Pour consulter les runs, télécharger
le snapshot dans un répertoire de travail local, puis ouvrir une copie de la base :

```bash
aws s3 cp "s3://$AIR_QUALITY_BUCKET/metadata/mlflow/registry.db" /tmp/airroute-mlflow.db
uv run --locked --only-group ml mlflow ui \
  --backend-store-uri sqlite:////tmp/airroute-mlflow.db --host 127.0.0.1 --port 5000
```

Cette UI locale ne doit pas servir à modifier la base canonique sur S3.

## Réexécuter une étape

Après présence des workflows sur la branche par défaut, sélectionner la branche
voulue dans le lancement manuel. Avant cela, le push déclenche la chaîne complète.

| Workflow | Entrées et résultat |
|----------|--------------------|
| `ci.yml` | Vérifie et publie les deux images ; fournit leurs digests. |
| `infra.yml` | `plan`, `status`, `up`, `start`, `stop`, `destroy`. `up` crée S3 si absent. |
| `etl.yml` | Digest ETL ; mode `bootstrap` ou `update` ; `skip_ingestion` facultatif. |
| `train.yml` | Digest Streamlit/ML ; entraîne depuis S3 et retourne une release. |
| `deploy.yml` | Digest Streamlit/ML et release ; vérifie les modèles puis remplace le conteneur. |

L’ETL bootstrap réimporte seulement les fichiers historiques dont le hash a changé.
Update collecte les nouvelles données ; il ne remplace pas un bootstrap historique
nécessaire à l’entraînement. Une mise à jour des données ne modifie pas une release
déployée : entraîner et déployer une nouvelle release pour actualiser l’inférence.

Pour arrêter/détruire avant que les workflows manuels soient disponibles sur
`main`, utiliser une session AWS temporaire disposant de la politique infra :

```bash
uv run --locked --only-group ops python scripts/aws_skeleton.py status \
  --project "$AWS_PROJECT" --bucket "$AIR_QUALITY_BUCKET"
uv run --locked --only-group ops python scripts/aws_skeleton.py stop \
  --project "$AWS_PROJECT" --bucket "$AIR_QUALITY_BUCKET" --apply
# Ou supprimer le calcul et le réseau :
uv run --locked --only-group ops python scripts/aws_skeleton.py destroy \
  --project "$AWS_PROJECT" --bucket "$AIR_QUALITY_BUCKET" --apply
```

S3, le paramètre Geod’air et les rôles OIDC de bootstrap sont conservés. Une
suppression définitive de ces données est une opération séparée.

## Accès réseau et retour arrière

Streamlit est public en **HTTP sans authentification ni TLS**, sur TCP 8501.
Aucun SSH n’est ouvert. SSM sert au déploiement. L’IPv4 change après stop/start ;
`status` retourne `public_ip` et `streamlit_url`.

Un conteneur de préparation télécharge la release avec le rôle EC2 et teste les
deux modèles avant le remplacement. Le conteneur public monte cette release en
lecture seule ; il ne reçoit pas de credentials. Son bridge `aifs-public` bloque
les connexions sortantes initiées par le dashboard, notamment IMDS. Le service
`aifs-web-firewall` réinstalle la règle après un redémarrage Docker. Le dashboard
charge les modèles locaux et n’a donc pas besoin d’accès S3 depuis son réseau.

Si le nouveau conteneur échoue à son contrôle de santé, le déploiement restaure
le conteneur précédent, avec sa propre release. Pour un retour arrière volontaire,
redéployer l’ancien digest et son ancien ID de release. Les anciens répertoires
`/var/lib/aifs/release.*` sont conservés ; surveiller l’espace disque et supprimer
manuellement uniquement les releases/images qui ne servent plus.

## Vérification locale et limites de validation

```bash
uv run --locked --only-group test pytest tests/deployment -q
docker compose --profile etl build
bash scripts/test_images.sh
docker compose up --wait streamlit
```

Sans release, le dashboard explique comment initialiser les modèles. Les tests
MLflow utilisent des séries synthétiques locales et exercent le véritable
entraînement, l’enregistrement, le rechargement et la prédiction via Streamlit.
Ils ne prouvent pas l’accès au compte AWS, à Geod’air, à Git LFS distant ou à GHCR.
L’essai réel reste à effectuer après le bootstrap décrit ci-dessus.
