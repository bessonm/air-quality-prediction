---
marp: true
theme: aifs
size: 16:9
paginate: true
header: "AIFS / Air Quality Prediction"
footer: "MVP - Prévision du NO₂ à Paris"
title: "Air Quality Prediction — Demo Day"
description: "prévision de pollution atmosphérique"
author: "Équipe projet AIFS"
lang: fr
--- 

<!-- _class: cover -->
<!-- _paginate: false -->
<!-- _header: "" -->

**DEMO DAY / AIFS**

# Prédiction de la qualité de l'air
## La météo permet-elle d'améliorer les prédictions ?

--- 

<!-- _class: features -->

![bg right:38% 85%](assets/city.svg)

<!-- _class: features -->

# Peut-on anticiper la pollution de demain ?

- Influence du trafic et autres émissions urbaines (chauffages, industries)
- Vent, température et dispersion

**Objectif : Valider que les prévisions météo permettent d'améliorer la prévision de dioxide d'azote (NO₂) moyen à Paris à J+1.**

--- 

<!-- _class: features -->

# Démonstration : demain à Paris

[Ouvrir l’application](http://ec2-15-237-138-59.eu-west-3.compute.amazonaws.com:8501/weather)

<!--
50 s — Cumul 1:20.
les données sont actualisées automatiquement et l’application est accessible sur AWS. Une différence entre les deux prédictions du jour ne prouve pas qu’un modèle est meilleur : c’est le rôle du test historique.
-->

--- 

<!-- _class: features -->

# La météo réduit l’erreur de prévision

![w:1080](assets/mae-mvp.svg)

**−29 %** vs Prophet seul · **−23 %** vs persistance

*360 journées communes de test — météo observée, pas prévue.*

<!--
35 s — Cumul 1:55.
Nous comparons d’abord nos modèles à la persistance : supposer que demain sera identique à la veille. Prophet seul ne bat pas cette référence. En revanche, avec les variables météorologiques, son erreur absolue moyenne passe de 6,41 à 4,53 microgrammes par mètre cube, soit une réduction de 29 %, et de 23 % face à la persistance. C’est un gain potentiel mesuré avec la météo réellement observée le jour cible. Il ne prouve pas encore le même gain en exploitation.
Source : artifacts/prophet_mlflow_aws/models.json, MAE 5,891929 / 6,407841 / 4,531800 ; RMSE 8,032844 / 8,415160 / 5,905203. Les pourcentages sont calculés sur les valeurs non arrondies.
-->

--- 

<!-- _class: features -->

# Mesurer le fond urbain, pas un axe routier

![w:1080](assets/stations-fond.svg)

**4 stations Airparif → une moyenne journalière.**

<!--
25 s — Cumul 2:20.
Nous avons choisi quatre stations de fond urbain : Paris 18e, 12e, 13e et 7e. Dans notre exploration, la station trafic du périphérique Est présente une concentration moyenne de NO₂ environ deux fois plus élevée que le fond. Nous voulons mesurer la pollution ambiante plutôt que l’effet immédiat d’un axe. Plusieurs stations réduisent la dépendance à un seul capteur. Nous calculons la moyenne des stations disponibles à chaque heure puis la moyenne journalière.
Source : notebook 001-analyse_no2_pm25_2015_2026_paris.ipynb, comparaison exploratoire fond/trafic (27,3 et 54,0 µg/m³). Limite : moyenne non pondérée, couverture variable et composition changeante, pas une mesure de l’exposition individuelle. Le schéma de stations est conceptuel, pas une carte.
-->

--- 

<!-- _class: features --> 

# Plus de 11 ans de données, trois sources

![w:1080](assets/sources-meteo.svg)

**Mesures horaires → agrégation journalière → dataset commun**

<!--
25 s — Cumul 2:45.
Nous combinons les observations de pollution Geod’air et les observations météo de Météo-France depuis 2015. Montsouris est une station de référence avec une excellente continuité historique. Les archives de prévisions ne couvrent pas toute notre période, d’où notre choix d’entraîner sur des observations. En production, Open-Meteo fournit les prévisions du lendemain.
Sources : docs/data.md ; notebook 002-exploration_meteo_france_paris.ipynb. Montsouris : 148 181 horodatages horaires uniques, aucun trou entre le 01/01/2010 et le 27/11/2026 à 04 h UTC dans les archives explorées. Cela ne signifie pas que chaque variable est renseignée à 100 %. Open-Meteo est interrogé aux coordonnées de référence de Montsouris mais sa maille n’est pas identique à une mesure ponctuelle.
-->

--- 

<!-- _class: features -->

# Cinq variables météo pour expliquer le NO₂

![w:1080](assets/variables-meteo.svg)

**Vent et température ressortent dans l’exploration.**

<!--
25 s — Cumul 3:10.
Le vent favorise la dispersion ; la température est associée aux cycles saisonniers, aux émissions et aux réactions chimiques. La pression, l’humidité et la pluie renseignent aussi sur les conditions atmosphériques. Nous avons retenu cinq variables communes aux deux fournisseurs et compatibles avec l’inférence. Le vent et la température ressortent particulièrement dans nos corrélations exploratoires. Nous n’avons pas démontré que ces cinq variables constituent le meilleur sous-ensemble.
Source : notebook 010-analyse_correlation_meteo.ipynb ; data card et manifeste MLflow. Les mécanismes évoqués sont plausibles, pas des causalités établies. La pluie est faiblement corrélée au NO₂ dans l’exploration. Une ablation sur validation temporelle permettrait de mesurer l’apport individuel. La direction du vent, le rayonnement et la hauteur de couche limite sont des pistes à étudier.
-->

--- 

<!-- _class: features -->

# Apprendre sur le passé, prédire le futur

![w:1080](assets/protocole.svg)

- Même jeu de test pour les trois références
- Modèles figés après entraînement
- MAE : écart moyen entre prévision et mesure

<!--
25 s — Cumul 3:35.
Pour une série temporelle, on ne mélange pas aléatoirement le passé et le futur. Nous entraînons les deux Prophet sur les premières années puis comparons leurs prédictions sur les mêmes 360 journées. Prophet apprend les tendances et les cycles du calendrier ; sa variante avec météo ajoute cinq variables explicatives. Nous évaluons avec la MAE, l’écart moyen en valeur absolue, dans l’unité de mesure du NO₂.
Dates effectives du manifeste : entraînement du 01/01/2015 au 21/11/2025 ; test du 25/11/2025 au 23/11/2026. 4 345 lignes sources, 4 270 retenues dans le jeu commun. La persistance suppose la disponibilité de la veille. Les modèles déployés n’utilisent pas directement les concentrations récentes comme entrées : uniquement la date et, pour la variante météo, les cinq régresseurs.
-->

--- 

<!-- _class: features -->

# Trois familles de modèles explorées

![w:1080](assets/familles-modeles.svg)

**Prophet pour le MVP ; modèles hybrides et neuronaux pour la suite.**

<!--
25 s — Cumul 4:00.
Nous avons aussi exploré XGBoost, qui peut corriger les erreurs de Prophet à partir des observations passées, et CNN-LSTM, un réseau capable d’apprendre des motifs temporels. Le notebook hybride avec météo donne une MAE NO₂ de 2,97 contre 5,69 pour sa persistance. C’est prometteur, mais son protocole est différent du MVP. Nous avons privilégié Prophet pour sa simplicité d’intégration et son faible coût de calcul, pas parce qu’il serait le meilleur modèle toutes expériences confondues.
Sources : notebooks 003, 004-hybride_meteo_no2_pm25 et 014-benchmark_cnn_lstm_weather. Ne pas comparer directement leurs scores au test MLflow. Voir annexes pour les résultats détaillés.
-->

--- 

<!-- _class: features -->

# Des données fiables, chaque jour à 8 h

![w:1080](assets/etl-quotidien.svg)

**Qualité · Traçabilité · Publication versionnée**

<!--
30 s — Cumul 4:30.
Chaque matin, notre pipeline collecte les nouvelles mesures Geod’air et les prévisions Open-Meteo. Il contrôle les valeurs, traite les doublons et les révisions, harmonise les unités puis agrège les données. Les données brutes sont conservées dans S3. Pour le NO₂, une nouvelle version n’est publiée qu’une fois validée, ce qui préserve la version précédente en cas d’échec. La prévision météo est refusée si les variables du jour cible sont incomplètes ou trop anciennes.
Sources : docs/arch/physic.md ; scripts/run_pipeline.py ; src/air_quality_prediction/mvp_s3.py. Cron déclenche un conteneur temporaire à 8 h dans le fuseau du serveur. L’ingestion Geod’air réexporte à partir de six jours avant la dernière observation. Pas de seuil minimal de couverture horaire NO₂ ; ce point reste une limite. Pas de réentraînement quotidien.
-->

--- 

<!-- _class: features -->

# Du notebook à une application sur AWS

![w:1080](assets/deploiement.svg)

**Entraînement manuel · ETL automatique · Inférence à la demande**

<!--
35 s — Cumul 5:05.
Nous séparons trois cycles de vie. L’entraînement s’effectue localement et les expérimentations sont suivies dans MLflow. Les modèles et les données sont conservés dans S3. En production, une instance EC2 héberge deux services de prédiction MLflow, FastAPI et Streamlit, ainsi que le serveur de suivi MLflow. Docker Compose rend l’ensemble reproductible et le pipeline quotidien fonctionne indépendamment des modèles. Les choix détaillés et les commandes de démarrage sont disponibles dans notre documentation et le CONTRIBUTING.
Source : docs/arch/physic.md ; compose.mlflow.yaml ; CONTRIBUTING.md. Instance t3.small, 2 vCPU/2 Gio, EBS 30 Gio ; cinq conteneurs permanents ; modèle chargé au démarrage ; manifeste explicite des versions. MLflow Tracking via tunnel SSH, artefacts transférés directement vers S3. Le schéma simplifie la vue de déploiement, sans détailler les flux IAM/SSH ni la base SQLite.
-->

--- 

<!-- _class: features -->

# Un potentiel à confirmer en conditions réelles

- **Météo observée ≠ météo prévue** pendant le test
- Modèles figés et retard Geod’air non simulé
- Station Montsouris ≠ maille Open-Meteo
- Instance unique ; observabilité encore partielle

> Le gain mesuré n’est pas encore un gain opérationnel démontré.

<!--
25 s — Cumul 5:30.
Notre principale limite est que le test utilise la météo réellement observée du jour cible. Les prévisions comportent des erreurs et proviennent d’une autre source. Nous n’avons pas simulé le délai réel de publication des mesures ni validé le fuseau Geod’air. Les modèles sont figés, et notre déploiement reste volontairement simple, sur une instance unique, avec un suivi technique mais pas encore de mesure continue de l’erreur en production.
Source : champ evaluation.limitations du manifeste MLflow. La persistance bénéficie d’une observation de la veille supposée disponible. Les archives Open-Meteo récentes offrent une piste pour un backtesting à horizon comparable, sous réserve de couverture des variables et de l’heure de disponibilité des runs.
-->

--- 

<!-- _class: features -->

<!-- _class: section -->

# De la preuve de concept à la prévision opérationnelle

- **Valider** sur les prévisions météo archivées
- **Améliorer** les modèles sur un benchmark commun
- **Industrialiser** le déploiement et le suivi des erreurs

**−29 %** d’erreur avec météo observée · **1 application déployée**

<!--
25 s — Cumul 5:55.
La priorité est de confirmer le gain météo avec de vraies prévisions archivées, puis de réentraîner et comparer l’hybride Prophet-XGBoost sur un protocole commun. Côté production, nous voulons historiser les prédictions, suivre leur qualité, automatiser le déploiement et le provisioning. En conclusion, nous avons construit toute la chaîne, de la collecte de données réelles jusqu’à une application accessible en ligne, et identifié les étapes nécessaires pour en faire un service prédictif plus fiable.
-->

--- 

<!-- _class: features -->

<!-- _class: cover -->
<!-- _paginate: false -->
<!-- _header: "" -->

# Merci !
## Questions / échanges

[Application](http://ec2-15-237-138-59.eu-west-3.compute.amazonaws.com:8501/weather) · [Documentation](https://bessonm.github.io/air-quality-prediction/) · [Dépôt GitHub](https://github.com/bessonm/air-quality-prediction)

<!-- Fin du parcours principal : 5 min 55 s estimées, hors questions. Les slides suivantes sont des annexes, à ouvrir uniquement si nécessaire. -->

--- 

<!-- _class: features -->

<!-- _class: section -->
<!-- _header: "AIFS / Annexes" -->

# Annexes

Choix scientifiques · Expérimentations · Architecture · Roadmap

<!-- Annexes hors chronométrage. -->

--- 

<!-- _class: features -->

<!-- _header: "AIFS / Annexes" -->

# Pourquoi quatre stations de fond ?

- Paris 18e · FR04004
- Paris 12e · FR04014
- Paris 13e · FR04037
- Paris 7e · FR04060

**Moyenne des stations valides par heure, puis moyenne des heures.**

<!--
Pourquoi plusieurs stations ? Limiter la dépendance à un point et mieux couvrir la ville. Pourquoi le fond ? Réduire l’influence immédiate des axes routiers. Pourquoi NO₂ ? Historique exploitable et périmètre de déploiement limité ; PM2.5 a aussi été étudié. Limite : la couverture horaire est mesurée, mais pas de seuil minimal imposé ; la composition des stations disponibles varie. La moyenne n’est ni une mesure de l’exposition de la population ni une carte de pollution. Voir notebook 001 et docs/arch/physic.md. Une carte réelle peut être ajoutée ici à partir d’un référentiel Airparif.
-->

--- 

<!-- _class: features -->

<!-- _header: "AIFS / Annexes" -->

# Pourquoi Montsouris ?

## 148 181 horodatages horaires uniques

- 17 postes présents dans les archives explorées
- Montsouris : aucun trou horaire sur 2010–nov. 2026
- Excellente disponibilité des principales variables
- Une référence stable, sans mélange de sites météo

<!--
Source : notebook 002, cellule station_coverage. Longchamp : 99,55 % de couverture temporelle ; Tour Eiffel : 96,33 %, altitude 330 m ; Montsouris : 100 % des horodatages attendus entre les bornes. Certaines variables restent manquantes : notamment la pression en 2025 et le vent en 2017. Le choix d’une seule station ne démontre pas l’homogénéité de la météo de toute la ville. Une comparaison multi-sites ou des données maillées constituent une suite possible.
-->

--- 

<!-- _class: features -->

<!-- _header: "AIFS / Annexes" -->

# Les cinq variables sont-elles optimales ?

| Variable | Spearman* | Décalage |
| :--- | --- | --- |
| Température moyenne | −0,432 | 2 j |
| Vitesse du vent | −0,426 | 0 j |
| Humidité | +0,277 | 13 j |
| Pression mer | +0,255 | 1 j |
| Précipitations | −0,119 | 0 j |

*Maximum en valeur absolue parmi les décalages de 0 à 30 jours.*

<!--
Source : notebook 010, sortie best_lags. Ce sont des corrélations exploratoires, pas des effets causaux ni des mesures d’importance dans Prophet. Les décalages choisis a posteriori ne constituent pas une validation ; le MVP utilise la météo du jour cible, pas ces lags optimaux. Le choix de cinq variables est un compromis disponibilité/harmonisation/simplicité. Direction du vent encodée par sinus/cosinus déjà préparée ; rayonnement utilisé dans l’hybride ; hauteur de couche limite à explorer. Étude d’ablation à conduire exclusivement sur entraînement/validation, avant test final.
-->

--- 

<!-- _class: features -->

<!-- _header: "AIFS / Annexes" -->

# Pourquoi des observations à l’entraînement ?

**2015–2026 :** profondeur historique des observations Météo-France.

**Archives de prévisions :** couverture plus récente et variable selon les modèles.

**Prochaine étape :** test sur des prévisions réellement disponibles à l’origine.

<!--
La profondeur historique justifie l’apprentissage sur observations, mais ne justifie pas à elle seule l’absence de test avec prévisions archivées. Open-Meteo Previous Runs API permet de récupérer des prévisions à échéance donnée, notamment sur des périodes récentes ; Single Runs API permet d’examiner des runs individuels. Vérifier la disponibilité des cinq variables, des modèles et des dates. Une prévision horaire à 24 h d’échéance n’est pas identique à toute la journée du lendemain collectée à 8 h : tenir compte des heures de publication et de l’origine. J+1 a été retenu pour l’utilité et la simplicité ; les sept jours sont déjà collectés, mais une extension nécessite une évaluation par horizon.
Référence : https://open-meteo.com/en/docs/previous-runs-api
-->

--- 

<!-- _class: features -->

<!-- _header: "AIFS / Annexes" -->

# Recherche : Prophet + XGBoost

![w:1080](assets/mae-hybride.svg)

**−48 % vs persistance dans cette expérimentation.**

<!--
Source : notebook 004-hybride_meteo_no2_pm25.ipynb, sorties enregistrées : NO₂ MAE persistance 5,69 ; Prophet 6,25 ; XGBoost 5,19 ; hybride 4,86 ; XGBoost météo 4,14 ; hybride météo 2,97. PM2.5 : persistance 3,14 ; hybride 3,03 ; hybride météo 2,43. Prophet walk-forward annuel pour générer des résidus hors échantillon ; XGBoost exploite notamment les retards, la moyenne mobile et 11 variables météo observées. Les dates, features, disponibilités et le protocole diffèrent du test de production. Vérifier les jours manquants et les retards effectifs avant de déployer. Réentraîner sur un jeu commun, puis publier dans MLflow et intégrer au serving.
-->

--- 

<!-- _class: features -->

<!-- _header: "AIFS / Annexes" -->

# Recherche : CNN-LSTM

![w:1080](assets/mae-cnn.svg)

*Benchmark exploratoire distinct du MVP.*

<!--
Source : notebook 014-benchmark_cnn_lstm_weather.ipynb. NO₂ : 620 prédictions, fenêtre 30 jours, MAE 5,5414 persistance ; 5,0239 univarié ; 4,8877 multivarié ; 4,7851 optimisé. PM2.5 : 669 prédictions, fenêtre 7 jours, MAE respectives 3,1593 / 3,0630 / 2,9525 / 2,8445. Les gains météo indiqués dans le notebook sont calculés en MSE, pas MAE ; ne pas mélanger ces métriques. CNN extrait des motifs locaux ; LSTM apprend les dépendances séquentielles. Le retard des observations et les différences de fenêtres compliquent le serving J+1. Ne pas présenter ces chiffres comme un benchmark commun avec Prophet.
-->

--- 

<!-- _class: features -->

<!-- _header: "AIFS / Annexes" -->

# Un benchmark vraiment comparable

- Même cible et mêmes dates de test
- Même horizon et même heure de prévision
- Même disponibilité des données historiques
- Prévisions météo archivées, non observations futures
- Sélection des variables sur validation uniquement

<!--
Le test MLflow est chronologique et commun aux deux Prophet et à la persistance, mais avec météo observée. La persistance suppose l’observation de la veille, dont le délai réel n’est pas simulé. Le fuseau Geod’air est supposé UTC. Les modèles restent figés, pas de réentraînement au cours du test. Le manifeste conserve une empreinte SHA-256 du dataset, les dates, les métriques et le commit, mais git_dirty=true indique que le commit seul ne permet pas de reproduire exactement le run. Conserver le dataset local et l’environnement correspondant.
-->

--- 

<!-- _class: features -->

<!-- _header: "AIFS / Annexes" -->

# Architecture : les vues détaillées

![w:1080](assets/deploiement.svg)

[Architecture logique](https://bessonm.github.io/air-quality-prediction/arch/logic/) · [Architecture physique](https://bessonm.github.io/air-quality-prediction/arch/physic/)

<!--
Approche inspirée de C4 : contexte, logique, trois vues de déploiement. ETL : cron et conteneur temporaire, S3 raw/curated/staging. Entraînement : poste local, tracking HTTP via tunnel SSH, artefacts directs S3, SQLite persistante, manifeste SCP. Inférence : Streamlit vers FastAPI, deux serveurs MLflow, données lues dans S3. Security Group : Streamlit 8501 public pour la démo ; SSH restreint ; ports 8000/5000 liés à localhost ; serving sur réseau Docker. IAM sur EC2, secrets .env hors Git. Ouvrir les trois diagrammes physiques dans la documentation si demandé. Application HTTP sans authentification : à sécuriser pour un usage durable.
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
| Versions des données / modèles | Détection de dérive, réentraînement |

<!--
Le contrôle de fraîcheur météo est bloquant pour le modèle avec météo ; l’âge des données NO₂ est exposé mais n’est pas un seuil bloquant. Le healthcheck vérifie notamment le modèle sans météo, pas l’ensemble de la chaîne. Les logs des prédictions réussies contiennent latence et versions. Les métriques MLflow sont hors ligne. Première étape : historiser chaque prévision émise (origine, cible, version du modèle et de la météo), la joindre à la mesure Geod’air lorsqu’elle arrive et calculer la MAE réelle. Ensuite alertes et politique champion/challenger contrôlée.
-->

--- 

<!-- _class: features -->

<!-- _header: "AIFS / Annexes" -->

# Industrialisation : prochaines étapes

![w:1080](assets/ci-cd.svg)

- Réorganiser les notebooks et les scripts réutilisables
- Harmoniser les dépendances uv et Docker
- Automatiser les tests, le provisioning et les déploiements

<!--
Le déploiement de l’application reste manuel via SSH, documenté dans CONTRIBUTING.md. Cible : Terraform pour les ressources AWS, GitHub Actions pour tests/build et déploiement, registre d’images, AWS OIDC pour l’authentification CI et éventuellement Systems Manager pour le déploiement distant. Il s’agit d’une architecture future, pas de fonctionnalités déjà en place. Sécuriser l’accès HTTPS, documenter la restauration SQLite et prévoir le rollback. Garder la distinction entre CI de la documentation et CI/CD de l’application.
-->
