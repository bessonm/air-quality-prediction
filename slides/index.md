---
marp: true
theme: aifs
size: 16:9
paginate: true
header: "AIFS / Air Quality Prediction"
footer: "MVP - Prévision du NO₂ à Paris"
title: "Air Quality Prediction — Demo Day"
description: "Prévision de pollution atmosphérique"
author: "Équipe projet AIFS"
lang: fr
---

<!-- _class: features compact -->
# Prédiction de la qualité de l'air

| | NO₂ | PM2.5 |
|---|---|---|
| Nature | Gaz | Particules fines |
| Sources | Trafic, combustion | Combustion, abrasion |
| Fond urbain | 27,3 µg/m³ | 12,1 µg/m³ |
| Périphérique Est | 54,0 µg/m³ | 14,7 µg/m³ |
| Écart relatif | +98 % | +21 % |

> La météo permet-elle d'améliorer la prédiction de la pollution atmosphérique ?

<!--
Andrea — 40 s — Cumul 0:40
Nous étudions deux polluants complémentaires : le NO₂, fortement lié au trafic local, et les PM2.5, susceptibles d'être transportées sur de longues distances. Leur contraste entre fond urbain et périphérique est différent. Notre objectif est de prédire leurs concentrations et de mesurer l'apport de la météo.
-->

---

<!-- _class: features compact -->
# Données et sélection des stations

![w:1000](assets/sources-meteo.svg)

- NO₂ : Paris 7e, 12e, 13e et 18e — stations de fond
- Historique 2015–2026 · météo de référence : Montsouris
- Cible du MVP : moyenne journalière du NO₂ à J+1

<!--
Mael — 20 s — Cumul 1:00
Nous sélectionnons quatre stations de fond parisiennes pour leur continuité historique. Geod'air fournit les concentrations, Météo-France les observations météo et Open-Meteo les prévisions. Le MVP cible le NO₂ journalier à J+1.
-->

---

<!-- _class: features -->
# Approche hybride : Prophet + XGBoost

**Prophet** — tendances et saisonnalités

**XGBoost** — apprentissage des résidus de Prophet

$$\widehat{y}_{t+1}=\widehat{y}^{Prophet}_{t+1}+\widehat{r}^{XGBoost}_{t+1}$$

- Historique, retards et calendrier
- Référence : persistance
- Extension possible avec les variables météo

<!--
Rayane — 45 s — Cumul 1:45
Prophet modélise la tendance et les cycles du calendrier. Nous testons ensuite XGBoost, un ensemble d'arbres, pour apprendre les erreurs résiduelles de Prophet à partir des informations historiques. La prédiction finale additionne la prévision Prophet et la correction XGBoost. Nous comparons cette approche à la persistance, puis étudions l'apport des variables météo.
-->

---

<!-- _class: features -->
# Approche hybride : CNN-LSTM

```text
Historique → CNN 1D → LSTM → Prédiction J+1
             Motifs   Mémoire
```

- CNN : extraction des motifs locaux
- LSTM : dépendances temporelles
- Fenêtres finales : NO₂ 30 jours · PM2.5 7 jours
- Optimisation des hyperparamètres avec Optuna

<!--
Stephan — 35 s — Cumul 2:20
Nous avons également étudié une approche deep learning. Le CNN extrait les motifs locaux du signal et le LSTM apprend les dépendances temporelles. Nous avons analysé les périodicités et testé différentes fenêtres historiques. Les fenêtres finales sont de trente jours pour le NO₂ et sept pour les PM2.5. Nous avons ensuite intégré la météo et optimisé les hyperparamètres avec Optuna.
-->

---

<!-- _class: features -->
# Démonstration : demain à Paris

[Ouvrir l'application Streamlit](http://ec2-15-237-138-59.eu-west-3.compute.amazonaws.com:8501/weather)

- Historique des concentrations
- Prévision du NO₂ à J+1
- Comparaison Prophet avec et sans météo

*MVP déployé : Prophet, sans les extensions hybrides.*

<!--
Mael — 30 s — Cumul 2:50
Voici le résultat concret du projet. L'application affiche l'historique et les prévisions du lendemain avec et sans météo. Les deux modèles servis sont des variantes de Prophet. Cette différence nous amène à examiner l'apport des variables météorologiques. Ouvrir l'application avant l'oral.
-->

---

<!-- _class: cnn -->

# Corrélations et intégration de la météo

![bg left:65% 95%](assets/weather-correlations.png)

### Variables retenues

- Vent
- Température
- Pression
- Humidité
- Précipitations

**Passage d'une approche univariée à multivariée.**

<!--
Stephan — 20 secondes.

Nous avons ensuite étudié les corrélations entre
les concentrations et les variables météorologiques.
Cette analyse nous a permis d'orienter la sélection
des variables à intégrer dans nos modèles.
-->

---

<!-- _class: features compact -->

# Impact de la météo sur les performances


| Modèle | Persistance | Sans météo | Avec météo | Gain météo |
|---|---:|---:|---:|---:|
| Prophet | 5,88 | 6,41 | **4,53** | −29,3 % |
| Prophet + XGBoost | 5,69 | 4,86 | **2,97** | −38,9 % |
| CNN-LSTM | 5,54 | 5,02 | **4,89** | −2,7 % |
| CNN-LSTM + Optuna | 5,54 | 5,13* | **4,79** | −6,7 %* |

**La météo améliore les performances prédictives.**

*NO₂ à J+1 · MAE en µg/m³*

<!--
Rayane — 30 secondes.

La persistance constitue notre référence.

L'ajout de la météo réduit la MAE de 29 %
pour Prophet, de 39 % pour Prophet + XGBoost
et de 2,7 % pour le CNN-LSTM.

L'optimisation du CNN-LSTM permet ensuite
d'atteindre une MAE de 4,79.

Prophet + XGBoost constitue une piste prometteuse,
mais les protocoles distincts empêchent un
classement direct des architectures.
-->
---

<!-- _class: features -->
# Pipeline ETL

![w:1080](assets/etl-quotidien.svg)

**Collecte · Transformation · Validation · Publication**

- Acquisition incrémentale, doublons et révisions
- Contrôles qualité et traçabilité S3

<!--
Stephan — 25 s — Cumul 4:05
Le pipeline quotidien collecte les observations et les prévisions météo. Il filtre les mesures invalides, traite les doublons et les révisions, puis agrège les données. Les données brutes et les rapports restent dans S3. Seules les données validées sont publiées.
-->

---

<!-- _class: features -->
# Architecture et déploiement

![w:1080](assets/deploiement.svg)

**Entraînement manuel · ETL automatique · Inférence à la demande**

<!--
Mael — 25 s — Cumul 4:30
Nous séparons trois cycles : entraînement local et versionnement MLflow, actualisation quotidienne des données, et inférence à la demande. Les services sont hébergés sur EC2 avec Docker Compose. FastAPI relie les modèles à Streamlit.
-->

---

<!-- _class: features -->
# Conclusion et perspectives

- La météo améliore les scores sur données observées.
- Valider le gain avec les prévisions réellement disponibles.
- Comparer les architectures sur un benchmark commun.
- Étendre aux PM2.5 et renforcer le suivi en production.

## Merci !

[Application](http://ec2-15-237-138-59.eu-west-3.compute.amazonaws.com:8501/weather) · [Documentation](https://bessonm.github.io/air-quality-prediction/) · [GitHub](https://github.com/bessonm/air-quality-prediction)

<!--
Andrea — 30 s — Cumul 5:00
Nous avons démontré le potentiel des données météorologiques et construit une application fonctionnelle de bout en bout. La prochaine étape est de confirmer ces gains avec les prévisions réellement disponibles, de comparer les architectures sur un protocole commun et d'étendre le système aux PM2.5. Merci.
-->

---
<!-- _class: cover -->
<!-- _paginate: false -->
<!-- _header: "" -->

# Annexes

---

<!-- _class: cnn -->
<!-- _header: "Annexes / Analyse exploratoire" -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# Analyse temporelle et fréquentielle

![w:530 h:340](assets/fft.png) ![w:530 h:340](assets/autocorrelation.png)

**Périodicités et dépendances temporelles**

Composante hebdomadaire du NO₂ · Saisonnalité annuelle

> Exploiter l'historique pour anticiper les concentrations.

---

<!-- _class: cnn -->
<!-- _header: "Annexes / Modélisation" -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# Architecture CNN-LSTM

```text
  Historique  ──→  CNN 1D  ──→  LSTM  ──→  Prédiction
   pollution       Filtrage     Mémoire        J+1
```

### CNN — Extraction des caractéristiques

Identification des motifs locaux du signal.

### LSTM — Apprentissage temporel

Exploitation des dépendances dans le temps.

**Une architecture adaptée aux séries temporelles.**

---

<!-- _class: cnn -->
<!-- _header: "Annexes / Analyse multivariée" -->
<!-- _footer: "Air Quality Prediction" -->

# Intégration de la météo

![w:650 h:420](assets/weather-correlations.png) ![w:400 h:420](assets/cnn-weather.png)

**Dispersion · Transport · Lessivage atmosphérique**

---

<!-- _class: features compact -->
<!-- _class: cnn -->
<!-- _header: "Annexes / Évaluation" -->
<!-- _footer: "Air Quality Prediction · Expérimentations" -->

# Optimisation et performances — benchmark distinct

**Optuna — 30 essais par polluant**

| Modèle | MAE | RMSE |
| :--- | :---: | :---: |
| Persistance | 5,83 | 7,98 |
| Prophet | 6,36 | 8,39 |
| CNN-LSTM | 5,35 | 7,14 |
| Prophet + météo | 4,45 | 5,82 |
| **CNN-LSTM + météo** | **4,27** | **5,54** |

*NO₂ — Prédiction J+1 — Erreurs en µg/m³*

**−20,3 % avec météo · −4,1 % par rapport à Prophet + météo**

## −20,3 % pour le NO₂

Réduction de l'erreur grâce à la météo.

*Optimisation univariée et benchmark final distincts. Provenance et protocole de ce tableau à confirmer avant utilisation ; voir le notebook 014 pour le benchmark final.*
*Météo observée lors de l'évaluation.*

---

<!-- _class: features compact -->
<!-- _footer: 'Sources : [Notebook 001](https://github.com/bessonm/air-quality-prediction/blob/main/notebooks/eda/001-analyse_no2_pm25_2015_2026_paris.ipynb) · [ETL pollution](https://github.com/bessonm/air-quality-prediction/blob/main/src/air_quality_prediction/pollution.py)' -->

# Moyenne journalière des stations de fond

| Exemple fictif à 10 h | Paris 18e | Paris 12e | Paris 13e | Paris 7e |
|---|---:|---:|---:|---:|
| NO₂ (µg/m³) | 20 | 24 | 24 | 28 |

**Moyenne horaire : (20 + 24 + 24 + 28) / 4 = 24 µg/m³.**

Concentration journalière = moyenne des heures disponibles.

- Moyenne non pondérée : pas une estimation de l’exposition de la population
- Stations et heures disponibles variables, aucun seuil minimal de couverture horaire NO₂
- Risque de variations artificielles, les pics horaires sont masqués

<!--
20 s
- Exemple illustratif : quatre valeurs présentes
- Moyenne spatiale puis temporelle
- Couverture mesurée, pas de seuil
-->

---

<!-- _class: features compact -->
<!-- _footer: 'Sources : [Notebook 002](https://github.com/bessonm/air-quality-prediction/blob/main/notebooks/eda/002-exploration_meteo_france_paris.ipynb) · [Open-Meteo — archives](https://open-meteo.com/en/docs/previous-runs-api) · [Données](https://bessonm.github.io/air-quality-prediction/data/)' -->

# Choix sources de données

**Open-Meteo** Les archives de prévisions ne couvrent pas toute la période 2015–2026 à échéance J+1 (la plupart depuis 2024).

| Entraînement et test | Inférence J+1 |
|---|---|
| Geod’air : NO₂ observé | Open-Meteo : météo prévue pour demain |
| Météo-France : météo observée à Montsouris | Coordonnées de référence de Montsouris |
| Historique horaire continu dans l’EDA | Cinq variables harmonisées, agrégées par jour UTC |

**Limite :** le modèle apprend sur la météo observée, puis reçoit de la météo prévue. Le gain en exploitation reste à mesurer.

<!--
25 s
- Montsouris : référence commune
- Pas dix ans de prévisions archivées J+1
- Observé ≠ prévu, station ≠ maille
-->

---

<!-- _class: features compact -->
<!-- _footer: 'Source : [Architecture physique — contrôles de qualité](https://bessonm.github.io/air-quality-prediction/arch/physic/)' -->

# ETL quotidien

| Contrôle | Règle |
|---|---|
| Mesures NO₂ | Validité = 1, valeurs finies ≥ 0, quatre stations |
| Doublons et révisions | Dédupliquer, privilégier les exports récents |
| Publication NO₂ | ≥ 30 jours, dates uniques et continues, journée en cours exclue, sans imputation |
| Météo J+1 | Couverture de 100 % des cinq variables, bornes physiques, UTC et fraîcheur ≤ 24 h |
| Traçabilité | Données brutes, rapports et versions conservés dans S3 |

<!--
25 s
- ETL quotidien, révisions récentes
- Contrôles à la publication et à l’inférence
- Pas d’imputation, repli sans météo
-->

---

<!-- _class: features -->
<!-- _header: "AIFS / Annexes" -->

# Protocole commun du MVP

![w:1080](assets/protocole.svg)

**MAE / RMSE** en µg/m³ — mêmes 360 journées.

<!--
Les deux Prophet sont figés, la persistance exploite la veille supposée disponible. Les dates effectives du manifeste sont 2015-01-01 à 2025-11-21 et 2025-11-25 à 2026-11-23. Les scores ne sont pas issus d'une simulation fidèle de l'exploitation. Le manifeste conserve une empreinte du dataset et le commit, mais git_dirty=true : conserver également le dataset et les modifications locales pour une reproduction exacte.
-->

---

<!-- _class: features -->
<!-- _header: "AIFS / Annexes" -->

# Observabilité : existant et suite

| Déjà en place | À construire |
| :--- | :--- |
| Logs et rapports ETL | Alertes automatiques |
| Santé API, âge des données | Tableau de bord de supervision |
| Latence des succès API | Mesure des erreurs en production |
| Versions des données / modèles | Dérive et réentraînement contrôlé |

<!--
La santé API ne vérifie pas toute la chaîne. Première étape : historiser les prévisions avec origine, cible, version du modèle et de la météo, puis les rapprocher des observations quand elles arrivent. Ensuite alertes et politique champion/challenger.
-->

---

<!-- _class: features -->
<!-- _header: "AIFS / Annexes" -->

# Industrialisation : prochaines étapes

![w:1080](assets/ci-cd.svg)

- Réorganiser notebooks et scripts réutilisables
- Harmoniser uv et Docker
- Automatiser tests, provisioning et déploiements

<!--
Architecture cible, non réalisée : Terraform, GitHub Actions, registre d'images, OIDC et éventuellement Systems Manager. Sécuriser HTTPS, prévoir restauration SQLite et rollback. La CI documentaire existante n'est pas une CI/CD de l'application.
-->


---

<!-- _class: cover -->
# antiseches


---

<!-- _class: features -->
<!-- _footer: 'Source : [Airparif — bilans et cartes](https://www.airparif.asso.fr/surveiller-la-pollution/bilans-et-cartes-annuels-de-pollution)' -->
# Choix des polluants

| Polluant | Décision |
|---|---|
| NO₂ | marqueur de pollution urbaine |
| PM2.5 | dynamique différente et complémentaire |
| PM10 | Hors périmètre : particules fines et grossières |
| O₃ | Hors périmètre : formation photochimique, autre dynamique |


---

<!-- _class: features -->
<!-- _footer: 'ex. réactions chimiques + NO₂  = nitrate (PM2.5)' -->

# Choix des polluants

## Un gaz: le Dioxyde d'azote (NO₂)
- Combustion : trafic, chauffage, industrie
- Irritation et atteintes respiratoires
- Contribue à l'ozone et particules  par formation secondaire

## Des particules fines : PM2.5 ("Particulate Matter" ≤ 2,5 µm)
- Combustion, agriculture, abrasion (pneu), formation secondaire
- Atteintes respiratoires et cardiovasculaires

<!--

NO₂ gaz fortement lié aux combustions en ville, et les particules fines, qui proviennent de sources plus diverses ou se forment dans l'atmosphère.
-->


---

<!-- _class: features -->
<!-- _footer: 'Source : [Notebook 001 — exploration pollution](https://github.com/bessonm/air-quality-prediction/blob/main/notebooks/eda/001-analyse_no2_pm25_2015_2026_paris.ipynb)' -->

# Le NO₂ est davantage marqué par le trafic local

| Concentrations moyennes historiques | NO₂ | PM2.5 |
|---|---:|---:|
| Fond urbain (µg/m³) | 27,3 | 12,1 |
| Périphérique Est (µg/m³) | 54,0 | 14,7 |
| Écart relatif | **+98 %** | **+21 %** |

Le NO₂ présente un contraste local plus marqué. Les PM2.5 peuvent rester en suspension et être transportées sur de grandes distances.


---

<!-- _class: features -->

## Dispersion différente :
- NO₂: très concentré près des sources d'émission et diminue rapidement avec la distance
- PM2.5: en suspension beaucoup plus longtemps et voyagent sur de longues distances

**Hypothèse :** la météo peut améliorer la prévision des deux polluants, avec des apports différents


---

<!-- _class: features -->
<!-- _footer: 'Source : [Notebook 001 — disponibilité des stations](https://github.com/bessonm/air-quality-prediction/blob/main/notebooks/eda/001-analyse_no2_pm25_2015_2026_paris.ipynb)' -->

# MVP - Choix du NO₂ à Paris

- **Paris :** territoire urbain dense, réseau de mesures et périmètre maîtrisable
- **NO₂ :** 4 stations de fond aux historiques bruts les plus fournis (environ 104 000 lignes chacune, 2015–2026)
- **Fond urbain :** limiter l’influence immédiate d’un axe routier & plusieurs stations réduisent la dépendance à un seul capteur
- **PM2.5 :** Paris Centre jusqu’en 2019, Les Halles depuis 2019, Paris 18e depuis 2022. Le réseau change davantage. Série moins homogène.

> Cible : concentration moyenne journalière de NO₂ à Paris, à J+1, en µg/m³.

<!--

- Choix par continuité historique
- PM2.5 : changements de stations
- Un polluant, une ville, un horizon
-->


---

<!-- _class: features compact -->
<!-- _footer: 'Sources : [Notebook 010 — exploration météo](https://github.com/bessonm/air-quality-prediction/blob/main/notebooks/eda/010-analyse_correlation_meteo.ipynb) · [Harmonisation des données](https://bessonm.github.io/air-quality-prediction/data/)' -->

# MVP - Choix des cinq variables météo

| Variable quotidienne | Lien avec la concentration de NO₂ |
|---|---|
| Vitesse moyenne du vent | Dispersion des émissions |
| Température moyenne | Chauffage, saisonnalité et réactions chimiques |
| Pression moyenne au niveau de la mer | Stagnation possible |
| Humidité relative moyenne | Indice des masses d’air et conditions de réaction chimiques |
| Cumul des précipitations | Effet indirect possible, Dépôt et conditions de dispersion|

<!--

- Pertinence physique et disponibilité
- Vent/température : signaux exploratoires
- Pression/humidité/pluie : indicateurs indirects
-->


---

<!-- _class: features -->
<!-- _footer: 'Sources : [Notebook 001](https://github.com/bessonm/air-quality-prediction/blob/main/notebooks/eda/001-analyse_no2_pm25_2015_2026_paris.ipynb) · [Documentation](https://bessonm.github.io/air-quality-prediction/)' -->
# MVP - Isoler l’apport météo

| Modèle | Information utilisée |
|---|---|
| Persistance | Dernière concentration : référence naïve |
| Prophet | Date, tendance et saisonnalités apprises |
| Prophet + météo | Même famille + cinq régresseurs météo |

<!--

- Baseline simple
- Comparaison contrôlée
-->


---

<!-- _class: features -->

# La météo réduit bien l’erreur de prévision

![w:1080](assets/mae-mvp.svg)

**−29 %** vs Prophet seul · **−23 %** vs persistance

*360 journées communes — météo observée, pas prévue.*

<!--

Avec la météo observée, l'erreur moyenne passe de 6,41 à 4,53 microgrammes par mètre cube, soit 29 % de moins. La MAE mesure l'écart moyen en valeur absolue, facile à interpréter. La RMSE donne davantage de poids aux grandes erreurs et confirme le gain. Il reste à le confirmer en production.
Notes : 
- MAE = moyenne de |prévision − observation| 
- RMSE = racine de la moyenne des erreurs au carré.
- Les deux sont en µg/m³, plus faible = mieux. La MAE décrit une erreur typique au sens de la moyenne absolue, la RMSE est sensible aux grandes erreurs
-->


---

<!-- _class: features -->

# Entrainement

![w:1080](assets/sources-meteo.svg)

- **2015–2025 :** apprentissage des tendances et cycles
- **2025–2026 :** 360 journées communes de test
- **Montsouris :** historique horaire continu

<!--

Nous avons privilégié dix années d'apprentissage pour observer plusieurs cycles saisonniers, et environ une année de test pour couvrir les quatre saisons sans mélanger passé et futur. Les 360 jours sont les dates communes effectivement évaluables après validation, pas un nombre choisi pour optimiser le résultat. Montsouris offre une excellente continuité historique. Les archives de prévisions ne couvrent pas toute la période 2015–2026 : nous apprenons donc sur les observations Météo-France et utilisons Open-Meteo en production.
Notes : dates effectives du manifeste : 01/01/2015–21/11/2025, test 25/11/2025–23/11/2026, 360 jours. 4 345 lignes sources, 4 270 communes après validation, 75 exclues sur l'ensemble, pas uniquement le test. Dix ans environ, pas une durée optimale démontrée : tester fenêtres récentes et changements structurels (Covid, renouvellement du parc automobile). Modèles figés, persistance suppose la veille disponible. Montsouris : 148 181 horodatages horaires uniques, 100 % des heures attendues entre 2010 et novembre 2026 dans l'exploration de 17 postes, pas 100 % des mesures de chaque variable. Station unique évite de mélanger les conditions de mesure, mais ne couvre pas les microclimats, Open-Meteo interrogé aux mêmes coordonnées, maille distincte. Archives récentes exploitables pour le test sous réserve de disponibilité des variables et des runs. Sources : notebook 002, manifeste MLflow, https://open-meteo.com/en/docs/previous-runs-api et https://open-meteo.com/en/docs/historical-forecast-api.
-->


---

<!-- _class: features -->

# ETL

![w:1080](assets/etl-quotidien.svg)

**Chaque matin :** collecte, contrôles et publication.

- Mesures invalides, doublons et révisions
- Unités et agrégations harmonisées

<!--

Une difficulté majeure est que les données ne sont pas toujours complètes et peuvent être corrigées après publication. Notre pipeline quotidien vérifie les mesures, traite les doublons, réintègre les révisions récentes et harmonise les variables. Les données brutes restent dans S3. Une nouvelle version NO₂ n'est publiée que si elle est valide. Si la météo est trop ancienne ou incomplète, le modèle météo refuse la prédiction.
Notes : validité Geod'air = 1, concentrations finies positives ou nulles, fenêtre incrémentale débutant six jours avant la dernière observation, pas d'imputation NO₂, jours UTC, fuseau Geod'air à confirmer. Météo : 168 heures pour J+1–J+7, couverture complète des cinq variables pour le jour cible, fraîcheur ≤24 h. Cron à 8 h dans le fuseau du serveur. Le repli sans météo ne couvre pas toutes les pannes de la chaîne. Source : docs/arch/physic.md, scripts/run_pipeline.py.
-->


---

<!-- _class: features -->

# Deploiement

![w:1080](assets/deploiement.svg)

**Entraînement manuel · ETL automatique · Inférence à la demande**

<!--

Nous avons séparé les cycles des données, des modèles et de l'application. Prophet apprend les tendances et les cycles du calendrier, avec ou sans météo. Il est léger à servir sur CPU. Les entraînements sont locaux, les modèles versionnés dans MLflow, les données et artefacts conservés dans S3. Sur EC2, Docker Compose héberge les services de prédiction, FastAPI et Streamlit. Le tout est documenté et reproductible.
Notes : EC2 t3.small, 2 vCPU/2 Gio, cinq conteneurs permanents et un temporaire ETL. MLflow Tracking et registre, SQLite persistante, manifeste des versions transféré manuellement, deux serving distincts. Baseline reçoit uniquement la date, variante météo date + cinq régresseurs, les observations récentes ne sont pas des entrées directes. SSH restreint, IAM, ports internes, Streamlit HTTP public pour la démo, à sécuriser. S3 initialisé par Boto3, provisioning EC2 et déploiement encore manuels. Sources : compose.mlflow.yaml, CONTRIBUTING.md, docs/arch/physic.md.
-->


---

<!-- _class: features -->

# Aller au-delà de Prophet : XGBoost

![w:1080](assets/mae-hybride.svg)

**−48 % vs persistance** dans cette expérimentation.

*Recherche non déployée — protocole distinct du MVP.*

<!--

Prophet apprend une tendance générale, mais ne réagit pas directement aux concentrations récentes. XGBoost, un ensemble d'arbres de décision, peut exploiter ces observations et apprendre à corriger les erreurs de Prophet. L'hybride avec météo atteint une MAE de 2,97 contre 5,69 pour sa propre persistance. C'est une piste prometteuse, pas une comparaison directe avec le MVP.
Notes : notebook 004-hybride_meteo_no2_pm25 : NO₂ MAE persistance 5,69, Prophet 6,25, XGBoost 5,19, hybride 4,86, XGBoost météo 4,14, hybride météo 2,97. PM2.5 : 3,14 / 3,03 / 2,43 pour persistance / hybride / hybride météo. Onze variables météo observées, retards de pollution, moyenne mobile, résidu de la veille, calendrier. Prophet walk-forward annuel, résidus hors échantillon. Vérifier disponibilité réelle des lags, dates et données, puis réentraîner sur benchmark commun avant publication MLflow. Ne pas présenter le gain comme un résultat opérationnel.
-->


---

<!-- _class: features -->

# Apprendre les séquences : CNN-LSTM

![w:1080](assets/mae-cnn.svg)

**Un réseau neuronal exploite les motifs et l'historique.**

*Recherche non déployée — benchmark distinct.*

<!--

Nous avons également testé un réseau neuronal qui apprend des motifs locaux et leur évolution dans le temps. Sur son propre jeu de test NO₂, l'ajout de météo améliore la MAE, puis l'optimisation la réduit encore. Cette approche est plus complexe à intégrer car elle exige des fenêtres historiques disponibles et cohérentes. Nous voulons comparer les trois familles à conditions égales.
Notes : notebook 014 : NO₂ 620 prédictions, fenêtre 30 j, MAE 5,5414 persistance / 5,0239 univarié / 4,8877 multivarié / 4,7851 optimisé, PM2.5 669 prédictions, fenêtre 7 j, MAE 3,1593 / 3,0630 / 2,9525 / 2,8445. Les pourcentages de gains du notebook sont en MSE, pas MAE. Vérifier le contrat temporel des variables météo et des fenêtres avant comparaison opérationnelle. Pas de classement global entre expériences.
-->


---

<!-- _class: features -->

# Limites et prochaines étapes

- **Valider :** rejouer les prévisions météo archivées à J+1
- **Améliorer :** benchmark commun, hybride, PM2.5
- **Surveiller :** mesurer les erreurs réelles et déclencher des alertes
- **Industrialiser :** CI/CD, provisioning et organisation du dépôt

> Le potentiel est démontré sur données observées, le gain opérationnel reste à confirmer.

<!--

Notre priorité est de vérifier le gain avec les prévisions réellement disponibles à l'heure de décision. Il faudra tenir compte du retard des mesures, vérifier les fuseaux et comparer toutes les architectures sur les mêmes données. Nous avons déjà les logs, rapports de qualité et versions, nous devons historiser les prédictions et mesurer leurs erreurs réelles. Enfin, automatiser le déploiement et intégrer l'hybride permettrait de passer à un service plus robuste.
Notes : six limites du manifeste : météo observée, modèles figés, persistance suppose la veille disponible, délai Geod'air non simulé, UTC Geod'air supposé, station Montsouris et maille Open-Meteo distinctes. Single Runs API ou Previous Runs API : une échéance fixe de 24 h n'est pas équivalente à une journée entière prévue à 8 h, vérifier disponibilité du run. Observabilité existante : logs ETL, qualité, durée, latence des succès API, santé API, fraîcheur, versions, pas d'alertes ni suivi continu de qualité. CI/CD future : Terraform, GitHub Actions, registre d'images, OIDC et déploiement contrôlé, séparer notebooks/scripts, harmoniser dépendances, HTTPS/authentification, rollback. Instance unique sans HA. Sources : manifeste, documentation physique, CONTRIBUTING.md.
-->
