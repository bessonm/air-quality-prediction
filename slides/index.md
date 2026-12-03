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

<!-- _class: cover -->
<!-- _paginate: false -->
<!-- _header: "" -->

**DEMO DAY / AIFS**

# Prédiction de la qualité de l'air
## La météo permet-elle d'améliorer les prédictions ?

---

<!-- _class: features -->

# La pollution de l'air : de quoi parle-t-on ?

## Un gaz: le Dioxyde d'azote (NO₂)
- Combustion fossile : trafic, chauffage, industrie
- Irritation et atteintes respiratoires
- Contribution à la formation d'ozone et de particules  (Par réactions chimiques de l'atmosphère, se transforment en nitrate, une partie des PM2.5).

## Des particules fines : PM2.5 ("Particulate Matter" ≤ 2,5 µm)
- Combustion fossile et agriculture (+ réaction dans l'air comme NO₂)
- Atteintes respiratoires et cardiovasculaires

<!--
30 s — Cumul 0:35.
NO₂ gaz fortement lié aux combustions en ville, et les particules fines, qui proviennent de sources plus diverses ou se forment dans l'atmosphère.
-->

---

<!-- _class: features -->

## Dispersion différente :
Le NO₂ reste très concentré près des sources d'émission (comme les grands axes) et diminue rapidement avec la distance. Les PM2.5 restent en suspension beaucoup plus longtemps et voyagent sur de longues distanceq (plus influencée par les conditions météo)

---

<!-- _class: features -->

![bg right:35% 85%](assets/city.svg)

# Pourquoi le NO₂ à Paris

- Caractéristique des activités urbaines (trafic et chauffage bois en IDF)
- Un historique de mesures depuis 2015
- Moins influencé par la météo (référence pour notre hypothèse)

**Notre cible :** concentration moyenne journalière à J+1.

- PM2.5 étudiées hors MVP déployé.

<!--
25 s — Cumul 1:00.
Nous avons choisi Paris et le NO₂ pour limiter le périmètre à un indicateur urbain disposant d'un historique exploitable. Le trafic explique une partie des variations, mais la météo peut apporter une information supplémentaire. Nous avons aussi expérimenté sur les PM2.5. Le prototype se concentre sur le lendemain, un horizon utile et plus simple à évaluer.
Notes : le notebook 001 compare le fond au trafic et suggère des dynamiques différentes entre NO₂ et PM2.5 ; cela ne prouve pas une causalité ni que le NO₂ est plus sensible à la météo. Nous collectons déjà J+1 à J+7, mais il faudrait évaluer chaque horizon avant de les proposer. La moyenne quotidienne ne permet pas de prévoir les pics horaires. Usage visé : information exploratoire, pas un service officiel d'alerte ni une estimation de l'exposition individuelle. Source : docs/index.md, notebooks 001 et 010.
-->

---

<!-- _class: features -->

# Démonstration : demain à Paris

[Ouvrir l’application](http://ec2-15-237-138-59.eu-west-3.compute.amazonaws.com:8501/weather)

<!--
ne prouve pas qu'un modèle est meilleur. c'est le rôle du test de validation.
-->

---

<!-- _class: features -->

# La météo réduit l’erreur de prévision

![w:1080](assets/mae-mvp.svg)

**−29 %** vs Prophet seul · **−23 %** vs persistance

*360 journées communes — météo observée, pas prévue.*

<!--
35 s — Cumul 2:20.
Avec la météo observée, l'erreur moyenne passe de 6,41 à 4,53 microgrammes par mètre cube, soit 29 % de moins. La MAE mesure l'écart moyen en valeur absolue, facile à interpréter. La RMSE donne davantage de poids aux grandes erreurs et confirme le gain. Il reste à le confirmer en production.
Notes : 
- MAE = moyenne de |prévision − observation| 
- RMSE = racine de la moyenne des erreurs au carré.
- Les deux sont en µg/m³, plus faible = mieux. La MAE décrit une erreur typique au sens de la moyenne absolue, la RMSE est sensible aux grandes erreurs
-->

---

<!-- _class: features -->

# Construire un indicateur de pollution urbaine

![w:1080](assets/stations-fond.svg)

**4 stations de fond :** Paris 18e, 12e, 13e, 7e

Moyenne des stations valides par heure, puis des heures par jour.
Moyenne non pondérée, pas une estimation populationnelle ; disponibilité variable, composition changeante, pas de seuil minimal horaire imposé. Cela peut introduire des variations artificielles ;
Sources : notebook 001, docs/data.md et docs/arch/physic.md

<!--
35 s — Cumul 2:55.
- fond urbain vs influence immédiate axe routier.
- EDA: périph Est = 2x + de NO₂ que le fond.
- quatre stations = répartition  mesure + indépendence d'un capteur.
- sélection motivée par historique exploitable ; pas de preuve que ces quatre sont optimales.  tester un panel constant et des seuils de couverture. Le SVG est conceptuel, pas une carte.
-->

---

<!-- _class: features -->

# Apprendre sur dix ans, évaluer sur un an

![w:1080](assets/sources-meteo.svg)

- **2015–2025 :** apprentissage des tendances et cycles
- **2025–2026 :** 360 journées communes de test
- **Montsouris :** historique horaire continu

<!--
40 s — Cumul 3:35.
Nous avons privilégié dix années d'apprentissage pour observer plusieurs cycles saisonniers, et environ une année de test pour couvrir les quatre saisons sans mélanger passé et futur. Les 360 jours sont les dates communes effectivement évaluables après validation, pas un nombre choisi pour optimiser le résultat. Montsouris offre une excellente continuité historique. Les archives de prévisions ne couvrent pas toute la période 2015–2026 : nous apprenons donc sur les observations Météo-France et utilisons Open-Meteo en production.
Notes : dates effectives du manifeste : 01/01/2015–21/11/2025 ; test 25/11/2025–23/11/2026, 360 jours. 4 345 lignes sources, 4 270 communes après validation ; 75 exclues sur l'ensemble, pas uniquement le test. Dix ans environ, pas une durée optimale démontrée : tester fenêtres récentes et changements structurels (Covid, renouvellement du parc automobile). Modèles figés ; persistance suppose la veille disponible. Montsouris : 148 181 horodatages horaires uniques, 100 % des heures attendues entre 2010 et novembre 2026 dans l'exploration de 17 postes, pas 100 % des mesures de chaque variable. Station unique évite de mélanger les conditions de mesure, mais ne couvre pas les microclimats ; Open-Meteo interrogé aux mêmes coordonnées, maille distincte. Archives récentes exploitables pour le test sous réserve de disponibilité des variables et des runs. Sources : notebook 002, manifeste MLflow, https://open-meteo.com/en/docs/previous-runs-api et https://open-meteo.com/en/docs/historical-forecast-api.
-->

---

<!-- _class: features -->

# Pourquoi ces cinq variables météo ?

![w:1080](assets/variables-meteo.svg)

**Vent et température :** signaux particulièrement intéressants pour le NO₂.

Choix pragmatique : pertinence, disponibilité et compatibilité des sources.

<!--
35 s — Cumul 4:10.
Le vent favorise la dispersion ; la température est associée aux saisons, au chauffage et à la chimie atmosphérique. La pression peut renseigner indirectement sur les régimes de stagnation, l'humidité et la pluie sur les conditions atmosphériques. Nous avons choisi cinq variables communes aux deux fournisseurs et très disponibles. Le vent ressort dans nos corrélations, mais la pluie beaucoup moins. Nous n'avons pas prouvé que ce sous-ensemble est optimal.
Notes : notebook 010, maximum absolu Spearman parmi lags 0–30 : vent −0,426 (0 j), température moyenne −0,432 (2 j), humidité +0,277 (13 j), pression +0,255 (1 j), pluie −0,119 (0 j). Les lags ne sont pas ceux du MVP, qui reçoit les valeurs du jour cible. Corrélation ≠ causalité ni importance prédictive ; analyse exploratoire, sélectionner sur train/validation uniquement. La pluie peut notamment accompagner des conditions de dispersion ; ne pas assimiler le NO₂ gazeux aux particules. Direction du vent (sin/cos), rayonnement, couche limite et données de trafic à étudier. Ablation pour mesurer l'apport individuel et redondance. Sources : notebook 010, docs/data.md.
-->

---

<!-- _class: features -->

# Des données brutes à une application fiable

![w:1080](assets/etl-quotidien.svg)

**Chaque matin :** collecte, contrôles et publication.

- Mesures invalides, doublons et révisions
- Unités et agrégations harmonisées
- Dernière version valide du NO₂ conservée

<!--
30 s — Cumul 4:40.
Une difficulté majeure est que les données ne sont pas toujours complètes et peuvent être corrigées après publication. Notre pipeline quotidien vérifie les mesures, traite les doublons, réintègre les révisions récentes et harmonise les variables. Les données brutes restent dans S3. Une nouvelle version NO₂ n'est publiée que si elle est valide. Si la météo est trop ancienne ou incomplète, le modèle météo refuse la prédiction.
Notes : validité Geod'air = 1, concentrations finies positives ou nulles ; fenêtre incrémentale débutant six jours avant la dernière observation ; pas d'imputation NO₂ ; jours UTC, fuseau Geod'air à confirmer. Météo : 168 heures pour J+1–J+7, couverture complète des cinq variables pour le jour cible, fraîcheur ≤24 h. Cron à 8 h dans le fuseau du serveur. Le repli sans météo ne couvre pas toutes les pannes de la chaîne. Source : docs/arch/physic.md, scripts/run_pipeline.py.
-->

---

<!-- _class: features -->

# Du notebook à une application sur AWS

![w:1080](assets/deploiement.svg)

**Entraînement manuel · ETL automatique · Inférence à la demande**

<!--
30 s — Cumul 5:10.
Nous avons séparé les cycles des données, des modèles et de l'application. Prophet apprend les tendances et les cycles du calendrier, avec ou sans météo. Il est léger à servir sur CPU. Les entraînements sont locaux, les modèles versionnés dans MLflow, les données et artefacts conservés dans S3. Sur EC2, Docker Compose héberge les services de prédiction, FastAPI et Streamlit. Le tout est documenté et reproductible.
Notes : EC2 t3.small, 2 vCPU/2 Gio, cinq conteneurs permanents et un temporaire ETL. MLflow Tracking et registre, SQLite persistante, manifeste des versions transféré manuellement, deux serving distincts. Baseline reçoit uniquement la date, variante météo date + cinq régresseurs ; les observations récentes ne sont pas des entrées directes. SSH restreint, IAM, ports internes ; Streamlit HTTP public pour la démo, à sécuriser. S3 initialisé par Boto3 ; provisioning EC2 et déploiement encore manuels. Sources : compose.mlflow.yaml, CONTRIBUTING.md, docs/arch/physic.md.
-->

---

<!-- _class: features -->

# Aller au-delà de Prophet : XGBoost

![w:1080](assets/mae-hybride.svg)

**−48 % vs persistance** dans cette expérimentation.

*Recherche non déployée — protocole distinct du MVP.*

<!--
30 s — Cumul 5:40.
Prophet apprend une tendance générale, mais ne réagit pas directement aux concentrations récentes. XGBoost, un ensemble d'arbres de décision, peut exploiter ces observations et apprendre à corriger les erreurs de Prophet. L'hybride avec météo atteint une MAE de 2,97 contre 5,69 pour sa propre persistance. C'est une piste prometteuse, pas une comparaison directe avec le MVP.
Notes : notebook 004-hybride_meteo_no2_pm25 : NO₂ MAE persistance 5,69 ; Prophet 6,25 ; XGBoost 5,19 ; hybride 4,86 ; XGBoost météo 4,14 ; hybride météo 2,97. PM2.5 : 3,14 / 3,03 / 2,43 pour persistance / hybride / hybride météo. Onze variables météo observées, retards de pollution, moyenne mobile, résidu de la veille, calendrier. Prophet walk-forward annuel, résidus hors échantillon. Vérifier disponibilité réelle des lags, dates et données, puis réentraîner sur benchmark commun avant publication MLflow. Ne pas présenter le gain comme un résultat opérationnel.
-->

---

<!-- _class: features -->

# Apprendre les séquences : CNN-LSTM

![w:1080](assets/mae-cnn.svg)

**Un réseau neuronal exploite les motifs et l'historique.**

*Recherche non déployée — benchmark distinct.*

<!--
25 s — Cumul 6:05.
Nous avons également testé un réseau neuronal qui apprend des motifs locaux et leur évolution dans le temps. Sur son propre jeu de test NO₂, l'ajout de météo améliore la MAE, puis l'optimisation la réduit encore. Cette approche est plus complexe à intégrer car elle exige des fenêtres historiques disponibles et cohérentes. Nous voulons comparer les trois familles à conditions égales.
Notes : notebook 014 : NO₂ 620 prédictions, fenêtre 30 j, MAE 5,5414 persistance / 5,0239 univarié / 4,8877 multivarié / 4,7851 optimisé ; PM2.5 669 prédictions, fenêtre 7 j, MAE 3,1593 / 3,0630 / 2,9525 / 2,8445. Les pourcentages de gains du notebook sont en MSE, pas MAE. Vérifier le contrat temporel des variables météo et des fenêtres avant comparaison opérationnelle. Pas de classement global entre expériences.
-->

---

<!-- _class: features -->

# Limites et prochaines étapes

- **Valider :** rejouer les prévisions météo archivées à J+1
- **Améliorer :** benchmark commun, hybride, PM2.5
- **Surveiller :** mesurer les erreurs réelles et déclencher des alertes
- **Industrialiser :** CI/CD, provisioning et organisation du dépôt

> Le potentiel est démontré sur données observées ; le gain opérationnel reste à confirmer.

<!--
35 s — Cumul 6:40.
Notre priorité est de vérifier le gain avec les prévisions réellement disponibles à l'heure de décision. Il faudra tenir compte du retard des mesures, vérifier les fuseaux et comparer toutes les architectures sur les mêmes données. Nous avons déjà les logs, rapports de qualité et versions ; nous devons historiser les prédictions et mesurer leurs erreurs réelles. Enfin, automatiser le déploiement et intégrer l'hybride permettrait de passer à un service plus robuste.
Notes : six limites du manifeste : météo observée, modèles figés, persistance suppose la veille disponible, délai Geod'air non simulé, UTC Geod'air supposé, station Montsouris et maille Open-Meteo distinctes. Single Runs API ou Previous Runs API : une échéance fixe de 24 h n'est pas équivalente à une journée entière prévue à 8 h ; vérifier disponibilité du run. Observabilité existante : logs ETL, qualité, durée, latence des succès API, santé API, fraîcheur, versions ; pas d'alertes ni suivi continu de qualité. CI/CD future : Terraform, GitHub Actions, registre d'images, OIDC et déploiement contrôlé ; séparer notebooks/scripts, harmoniser dépendances, HTTPS/authentification, rollback. Instance unique sans HA. Sources : manifeste, documentation physique, CONTRIBUTING.md.
-->

---

<!-- _class: cover -->
<!-- _paginate: false -->
<!-- _header: "" -->

# Merci !
## De la donnée brute à la prédiction en production

[Application](http://ec2-15-237-138-59.eu-west-3.compute.amazonaws.com:8501/weather) · [Documentation](https://bessonm.github.io/air-quality-prediction/) · [Dépôt GitHub](https://github.com/bessonm/air-quality-prediction)

<!--
5 s — Cumul 6:45.
Nous avons mesuré un gain potentiel de la météo et construit une application fonctionnelle de bout en bout. Merci.
Fin du parcours principal. Pour viser 6 min, réduire la démo de 10 s et les explications des slides 6, 7, 8, 11, 12, 13 de 5 à 10 s ; conserver la limite scientifique.
-->

---

<!-- _class: section -->
<!-- _header: "AIFS / Annexes" -->

# Annexes

Détails méthodologiques · Architecture · Roadmap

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

# Architecture : les vues détaillées

![w:1080](assets/deploiement.svg)

[Architecture logique](https://bessonm.github.io/air-quality-prediction/arch/logic/) · [Architecture physique](https://bessonm.github.io/air-quality-prediction/arch/physic/)

<!--
Ouvrir les trois vues détaillées si nécessaire. ETL temporaire, entraînement local et registre, serving indépendant. La base SQLite persiste sur volume ; ne pas supprimer ce volume lors d'un arrêt. Accès S3 via IAM sur EC2. L'application est exposée en HTTP pour la démonstration.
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
