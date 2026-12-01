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

## Proposition AWS minimale

Une seule EC2 Amazon Linux 2023 x86_64 héberge Docker. S3 reste le stockage du
pipeline. Le conteneur ETL est ponctuel ; Streamlit reste un démonstrateur basé
sur ses CSV embarqués. Les images sont publiées sur **GHCR**, pas sur ECR.

Aucun port entrant n'est ouvert dans le Security Group. Streamlit est lié à
`127.0.0.1:8501` sur l'instance et accessible par **tunnel Systems Manager**.
L'utilisateur doit donc avoir une identité AWS autorisée : cette livraison n'est
pas un site public. Le réseau Docker de Streamlit est interne et n'a pas d'accès
sortant aux credentials de l'instance. L'ETL utilise le rôle IAM de l'EC2 avec
boto3 ; IMDSv2 est obligatoire, avec hop limit 2 pour le conteneur.

Le VPC dédié possède un sous-réseau et une route Internet. Une IPv4 publique
automatique sert uniquement aux communications sortantes HTTPS : SSM, GHCR,
S3 et sources de données. Elle change après un arrêt/redémarrage, sans impact sur
le tunnel SSM. Il n'y a ni Elastic IP, ni NAT Gateway, ni VPC endpoints payants,
ni load balancer. `10.42.0.0/16` et `10.42.1.0/24` sont des **valeurs de configuration
choisies**, modifiables via `--vpc-cidr` et `--subnet-cidr`, pas un réseau découvert
sur le compte AWS. Elles doivent être compatibles avec les autres réseaux du compte.

## Budget nul : décision préalable obligatoire

**Ne lancer aucune commande `--apply` ni aucun workflow AWS tant que le titulaire
du compte n'a pas validé la possibilité d'assumer les frais éventuels.** Le seul
mode garanti sans consommation AWS est le développement local. Si aucun frais
n'est acceptable et que la couverture du compte n'est pas certaine, rester local.

Le script vérifie le marquage AWS `FreeTierEligible` du type d'instance et de l'AMI.
Ce contrôle technique ne vérifie ni l'âge du compte, ni ses crédits, ni les usages
déjà consommés. Les règles dépendent du compte et peuvent évoluer : consulter
[le Free Tier EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html)
et la console Billing avant chaque session réelle.

| Ressource | Risque de coût | Après `stop` | Après `destroy` |
|-----------|----------------|--------------|-----------------|
| EC2 | Temps d'exécution hors couverture du compte. | Calcul arrêté. | Instance terminée. |
| EBS gp3 | Volume conservé, y compris instance arrêtée. | Toujours facturable. | Volume racine supprimé (`DeleteOnTermination`). |
| IPv4 publique | Allocation d'une IPv4 pendant l'exécution. | Libérée par AWS. | Libérée. |
| S3 | Stockage, requêtes, transferts et éventuelles versions déjà actives. | Conservés. | **Conservés et toujours potentiellement facturables.** |
| Réseau | Transferts sortants suivant destinations et volumes. | Réduits. | Les transferts S3 restent possibles. |
| SSM / Parameter Store | Vérifier les quotas et options ; utiliser un paramètre Standard et les fonctions standard pour EC2. | Paramètre conservé. | Paramètre conservé. |
| GitHub | Minutes Actions, stockage et transfert GHCR selon le plan du dépôt. | Indépendant. | Indépendant. |

Le type initial proposé est `t3.micro`, avec 8 Gio de disque chiffré. Le mode
CPU **standard** évite les crédits CPU « unlimited » facturables pour t2/t3.
Cela ne garantit pas que le pipeline historique tienne en mémoire. Sur l'EC2,
l'ETL est limité à 512 Mio et Streamlit à 384 Mio. Pendant l'ETL, Streamlit est
arrêté puis relancé, y compris si le pipeline échoue, pour réduire la pression
mémoire. Un exit code 137 nécessite de revoir le volume traité ou le
dimensionnement ; **aucun agrandissement automatique** n'est effectué.
Surveiller aussi le disque lors des mises à jour d'images. Après avoir validé une
version et conservé le digest de retour arrière, supprimer les anciennes images
inutilisées explicitement. Les logs Docker sont bornés.

Les alertes de budget ne constituent pas un plafond de dépense. Aucun arrêt
automatique n'est prétendu ici : arrêter ou détruire après chaque démonstration.

## Initialisation manuelle IAM et OIDC

Cette section prépare le compte ; **ses commandes AWS ne doivent être exécutées
qu'après validation**. Utiliser une session administrateur temporaire, par exemple
AWS IAM Identity Center / SSO. Aucune clé AWS permanente dans GitHub.

### 1. Choisir les paramètres et générer les politiques hors ligne

Choisir le bucket **déjà existant**, dans la même région que l'instance. Exemple
de variables non secrètes à adapter au compte :

```bash
export AWS_ACCOUNT_ID=123456789012
export AWS_DEFAULT_REGION=eu-west-3
export AWS_PROJECT=airroute-school
export AIR_QUALITY_BUCKET=nom-du-bucket-existant
export AIRROUTE_NAME="$AWS_PROJECT-$AWS_DEFAULT_REGION"

uv run --locked --only-group ops python scripts/render_iam.py \
  --account "$AWS_ACCOUNT_ID" --region "$AWS_DEFAULT_REGION" \
  --project "$AWS_PROJECT" --bucket "$AIR_QUALITY_BUCKET" \
  --subject 'repo:bessonm/air-quality-prediction:environment:aws-skeleton'
```

Cette génération n'appelle pas AWS. Vérifier le **`sub` OIDC exact** de votre dépôt :
certains dépôts utilisent désormais des identifiants immuables dans ce champ.
Adapter `--subject` à cette valeur, sans joker. Le fournisseur doit avoir l'audience
`sts.amazonaws.com`. Voir la [documentation GitHub OIDC/AWS](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws).

Les fichiers générés dans `/tmp/airroute-iam/` séparent :

- `trust.json` : confiance OIDC limitée au dépôt et à l'environnement choisi.
- `instance-boundary.json` : plafond de permissions du rôle EC2, SSM et préfixes
  S3 requis ; aucune suppression S3 ni administration IAM.
- `infra-policy.json` : création et destruction des ressources du projet dans
  la région choisie, type EC2 fixé, rôle EC2 soumis à la boundary.
- `deploy-policy.json` : commandes SSM uniquement sur les instances taguées du projet.
- `viewer-policy.json` : tunnel SSM pour les identités autorisées à consulter le dashboard.

Les permissions de lecture globale requises par certaines API AWS utilisent
`Resource: "*"`, limitées à la région quand applicable. Les mutations utilisent
les tags `Project` et `ManagedBy=airroute-boto3`, les ARN de rôles exacts et le
bucket choisi. Le rôle de provisioning ne peut pas retirer la boundary.
Faire relire ces politiques et les valider avec IAM Access Analyzer avant usage
réel ; les tests locaux ne remplacent pas cette validation dans le compte.

### 2. Fournisseur OIDC et rôles GitHub

Réutiliser le fournisseur IAM OIDC `token.actions.githubusercontent.com` s'il
existe. **Seulement s'il est absent**, le créer une fois :

```bash
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com
```

Créer la boundary, puis les deux rôles de bootstrap. Ces ressources sont
conservées lors de la destruction de l'EC2 afin de permettre une nouvelle session.
Les commandes ci-dessous sont celles de la **première initialisation** ; si les
rôles existent, les vérifier et mettre à jour leurs politiques au lieu de créer
des doublons.

```bash
aws iam create-policy --policy-name "$AIRROUTE_NAME-boundary" \
  --policy-document file:///tmp/airroute-iam/instance-boundary.json

aws iam create-role --role-name "$AIRROUTE_NAME-github-infra" \
  --assume-role-policy-document file:///tmp/airroute-iam/trust.json
aws iam put-role-policy --role-name "$AIRROUTE_NAME-github-infra" \
  --policy-name airroute-infra --policy-document file:///tmp/airroute-iam/infra-policy.json

aws iam create-role --role-name "$AIRROUTE_NAME-github-deploy" \
  --max-session-duration 10800 \
  --assume-role-policy-document file:///tmp/airroute-iam/trust.json
aws iam put-role-policy --role-name "$AIRROUTE_NAME-github-deploy" \
  --policy-name airroute-deploy --policy-document file:///tmp/airroute-iam/deploy-policy.json
```

Le rôle de déploiement autorise des sessions de 3 heures pour suivre l'ETL jusqu'à
son terme. SSM limite l'exécution de l'ETL à 2 heures. Changer le type d'instance
nécessite aussi de régénérer la politique avec `render_iam.py --instance-type …`
et de vérifier le budget. Le bootstrap IAM n'est pas modifié automatiquement.

### 3. Bucket et clé Geod'air

`up` appelle la fonction de `scripts/init_s3.py` pour initialiser le bucket existant :
vérification du propriétaire et de la région, blocage public, conservation du
chiffrement existant et création des marqueurs de préfixes manquants.
Aucun dataset n'est remplacé par cette initialisation. Le script peut aussi être
utilisé séparément ; sans `--apply`, il ne contacte pas AWS :

```bash
uv run --locked --only-group ops python scripts/init_s3.py \
  --bucket "$AIR_QUALITY_BUCKET" --region "$AWS_DEFAULT_REGION"
```

La création d'un bucket absent nécessite **en plus** `--create-bucket`, avec les
permissions de l'opérateur. Le workflow `infra.yml` ne crée pas de nouveau bucket.
Un bucket utilisant une clé KMS client exige de compléter la boundary et la
politique du rôle avec les permissions sur cette clé précise ; ne pas remplacer
son chiffrement pour contourner ce besoin.

Dans la console Parameter Store, créer manuellement un paramètre **Standard,
SecureString**, nommé `/airroute-school/geodair-api-key` (adapter au projet), avec
la clé AWS gérée `alias/aws/ssm`. Le script distant récupère sa valeur au moment
du lancement et la supprime du fichier temporaire après l'exécution. La valeur
n'apparaît ni dans la commande SSM ni dans les paramètres des workflows.
Une exécution `--skip-ingestion` n'a pas besoin de cette clé. Les administrateurs
root/Docker restent capables de lire l'environnement d'un conteneur en cours.

### 4. Environnement GitHub et images

Créer l'environnement **`aws-skeleton`** dans GitHub, avec approbation manuelle et
branches de déploiement autorisées : `main`, et temporairement
`feat/data-engineering` si nécessaire après revue. Les protections doivent être
configurées dans GitHub ; le YAML seul ne crée pas de reviewer. Si le plan GitHub
ne permet pas cette protection, limiter strictement les personnes pouvant lancer
les workflows et effectuer la validation manuellement avant tout lancement.

Les fichiers des workflows manuels doivent être présents sur la branche par
défaut pour que GitHub permette leur déclenchement. Ensuite, sélectionner une
branche autorisée contenant la version revue des scripts.

Configurer ses variables :

| Variable | Valeur |
|----------|--------|
| `AWS_REGION` | Région du bucket, par défaut `eu-west-3`. |
| `AIR_QUALITY_BUCKET` | Nom exact du bucket existant. |
| `AWS_PROJECT` | `airroute-school` par défaut, constant durant tout le cycle de vie. |
| `AWS_INSTANCE_TYPE` | Type revu dans le compte ; `t3.micro` par défaut. |
| `AWS_INFRA_ROLE_ARN` | `arn:aws:iam::<compte>:role/<projet>-<région>-github-infra`. |
| `AWS_DEPLOY_ROLE_ARN` | `arn:aws:iam::<compte>:role/<projet>-<région>-github-deploy`. |

Le workflow CI teste les PR. Après réussite, il publie les images des PR issues
du même dépôt, ainsi que celles lancées manuellement. Les forks et Dependabot sont
testés **sans publication**. Aucun workflow PR n'a de permission OIDC AWS. Les
images de PR restent des candidats à revoir avant déploiement.

Après la première publication, rendre les deux packages GHCR **publics** dans
leurs paramètres : `air-quality-prediction-etl` et
`air-quality-prediction-streamlit`. C'est le choix simple de cette version pour
éviter un token de registre sur EC2 ou dans l'historique SSM. Les quatre CSV
embarqués doivent donc être publiables. Si les images doivent rester privées,
ne pas utiliser ce déploiement sans adapter leur authentification.

Chaque publication fournit dans le résumé Actions une référence immuable
`ghcr.io/bessonm/air-quality-prediction-<composant>@sha256:…`. Les workflows de
déploiement et d'ETL refusent les tags mutables comme `latest`, les autres registres
et les images appartenant à un autre dépôt.

## Provisionner, déployer et consulter

Les opérations ci-dessous ne sont pas exécutées pendant les tests locaux.

1. Lancer `infra.yml` avec `plan` : affiche les paramètres sans appeler AWS.
2. Après revue du compte, lancer `infra.yml` avec `up` et cocher la confirmation
   des frais possibles. Le script initialise S3, crée/réutilise le réseau et le rôle,
   puis crée **au plus une instance** et attend SSM/Docker. En cas d'échec, des
   ressources taguées peuvent rester : consulter `status`, puis corriger ou détruire.
3. Lancer `deploy.yml` avec le digest Streamlit revu et la confirmation de coût.
   Le déploiement vérifie la santé HTTP et restaure le conteneur précédent en cas
   d'échec du nouveau. Redéployer un ancien digest permet un retour arrière volontaire.
4. Récupérer l'`instance_id` via `infra.yml` → `status`. Avec AWS CLI, le plugin
   Session Manager et une identité à laquelle la politique viewer est accordée :

```bash
aws ssm start-session --region "$AWS_DEFAULT_REGION" --target "$INSTANCE_ID" \
  --document-name AWS-StartPortForwardingSession \
  --parameters '{"portNumber":["8501"],"localPortNumber":["8501"]}'
```

Ouvrir <http://localhost:8501>. Le trafic distant traverse le tunnel SSM chiffré ;
le HTTP est local au tunnel. Aucune règle SSH n'est nécessaire.
Voir [le port forwarding Session Manager](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-sessions-start.html#sessions-start-port-forwarding).

5. Lancer `etl.yml` avec le digest ETL. Le dashboard est indisponible pendant le
   traitement et redémarre ensuite. Le résultat SSM et le code du conteneur sont
   propagés au workflow ; les rapports complets sont dans S3 sous `logs/pipeline/`
   et `metadata/pipeline/`. Aucun scheduler quotidien n'est ajouté à ce stade.
6. Après l'essai, lancer `infra.yml` → `stop`, ou de préférence `destroy` pour
   supprimer aussi le disque de calcul.

Les commandes locales équivalentes utilisent la même implémentation Boto3 et
une session AWS temporaire :

```bash
# Aperçu hors ligne
uv run --locked --only-group ops python scripts/aws_skeleton.py plan --bucket "$AIR_QUALITY_BUCKET"
# Provisionnement réel uniquement après validation
uv run --locked --only-group ops python scripts/aws_skeleton.py up \
  --bucket "$AIR_QUALITY_BUCKET" --apply --acknowledge-costs
# Arrêt et destruction (pas de suppression S3)
uv run --locked --only-group ops python scripts/aws_skeleton.py stop --bucket "$AIR_QUALITY_BUCKET" --apply
uv run --locked --only-group ops python scripts/aws_skeleton.py destroy --bucket "$AIR_QUALITY_BUCKET" --apply
```

Utiliser les mêmes `--project` et `--region` à chaque opération si les valeurs par
défaut ont été changées. `start` redémarre une instance arrêtée avec confirmation
de coût. `up` ne remplace ni ne redimensionne une instance existante. Les ressources
sont retrouvées par tags ; aucune state file locale ni Terraform n'est nécessaire.
Lancer une seule opération locale à la fois. Les workflows partagent un groupe de
concurrence et les opérations distantes un verrou `flock` sur l'instance.

Une annulation côté GitHub ne garantit pas l'arrêt instantané d'une commande SSM.
Vérifier son identifiant dans SSM avant de relancer. En cas d'interruption brutale,
inspecter `airroute-etl` ou `airroute-streamlit-previous`, supprimer seulement le
conteneur interrompu après diagnostic et redémarrer Streamlit si nécessaire.
Les scripts refusent d'écraser ces états ambigus. Il n'y a pas de purge automatique
des ressources non reconnues.

## Destruction et données conservées

`destroy` termine l'instance et attend sa terminaison, puis supprime les ressources
réseau taguées et le rôle/profil d'instance. Une deuxième exécution sur un état
absent est sans effet. Des ressources ajoutées manuellement peuvent bloquer AWS :
le script ne les supprime pas arbitrairement.

Le bucket, ses objets, son chiffrement et ses versions sont conservés. Le paramètre
Geod'air, le fournisseur OIDC, les rôles GitHub et la boundary du bootstrap sont
également conservés. Leur suppression définitive est une opération manuelle
séparée, à faire seulement s'ils ne servent plus. Ne pas supprimer un fournisseur
OIDC partagé avec d'autres projets.

## Validation restant à faire dans le compte

Les tests automatisés sont hors AWS : rendu Streamlit dans l'image, santé HTTP,
aide ETL sans réseau, contrôles Boto3 simulés, protections de destruction,
idempotence de réutilisation et syntaxe des workflows. Le pipeline complet ne peut
pas être validé sans S3 et les accès sources.

Après autorisation, vérifier dans cet ordre : politiques IAM effectives et OIDC,
propriétaire/chiffrement du bucket, éligibilité et couverture financière réelles,
bootstrap EC2 et accès SSM, pull GHCR public, tunnel et rendu Streamlit, ETL avec
rapports S3, redéploiement/retour arrière, arrêt/redémarrage, destruction puis
vérification de la présence des données S3 et de l'absence de calcul/disque résiduels.
Contrôler Billing après l'essai : les coûts peuvent apparaître avec retard.
