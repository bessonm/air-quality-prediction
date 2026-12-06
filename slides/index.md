---
marp: true
theme: aifs
size: 16:9
paginate: true
header: ''
footer: ''
title: 'Demo Day - AIFS'
lang: fr
---

<!-- _class: cover -->
<!-- _paginate: false -->
<!-- _header: "" -->

**DEMO DAY / AIFS**

# Prédiction de la qualité de l'air
## La météo permet-elle d'améliorer les prédictions ?

<!--
10 s
-->
---

<!-- _class: cover -->

<!-- _class: cover -->

# Sommaire

**01 — Démarche scientifique**

**02 — Démonstration et résultats**

**03 — Architecture**

**04 — Conclusion et perspectives**

<!--
10 s - 20s
-->

---

<!-- _class: cover -->

**01 / DÉMARCHE SCIENTIFIQUE**

## Des choix guidés par les données

<!--
20 - 25 s
-->

---

<!-- _class: features compact -->
<!-- _footer: 'Sources : [Data Cards](https://bessonm.github.io/air-quality-prediction/data/)' -->

# Sources identifiées

| Source | Usage | Licence |
|---|---|---|
| Geod’air | Historiques observé | Ouverte 2.0 |
| Météo-France | Historique observé | Ouverte 2.0 |
| Open-Meteo | Historique de prévision | CC BY 4.0 |

<!--
25 - 45 s
-->

---

<!-- _class: features compact -->
<!-- _header: "MVP - Démarche - périmètre géographique" -->
<!-- _footer: 'Sources : [Geodair - carte des stations](https://www.geodair.fr/donnees/referentiel-mesure)' -->

<style scoped>
.comparison {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 30px;
  align-items: start;
  text-align: center;
}

.comparison h3 {
  margin: 0 0 15px;
  font-size: 26px;
}

.comparison img {
  width: 100%;
  height: 390px;
  object-fit: contain;
  border-radius: 8px;
}

.comparison p {
  font-size: 20px;
  margin-top: 15px;
  color: #64748b;
}
</style>

<div class="comparison">

<div>

### Île-de-France

<img src="assets/station-idf.png">

Forte densité, nombreuses stations

</div>

<div>

### Vallée de l’Arve

<img src="assets/station-arve-gen.png">

Aucune station locale dans la vallée

</div>
</div>

> **Décision:** Paris

<!--
45 - 1'15
- Zones intuitivement polluées avec un impact santé / env
- Retiens dispo des données et plus impact population
-->

---

<!-- _class: features compact -->
<!-- _header: "MVP - Démarche - choix du polluant" -->
<!-- _footer: 'Sources : [Geodair - réglementation](https://www.geodair.fr/reglementation)' -->

# Quels polluants retenir ? 

| Polluant | Principales sources |
|---|---|
| PM10 / PM2.5 (particules fines) | **Chauffage bois**, **trafic**, agriculture |
| NO₂ (dioxydes d'azote) | **trafic** |
| SO₂ (dioxyde de soufre) | Industrie, raffineries |
| Ozone (O₃) | Formation secondaire (par réactions chimiques) |
| Ammoniac (NH₃) | Agriculture (95 %)|

> **Décision :** PM2.5 & NO₂

<!--
1'15 - 1'30
- qualité de l'air = nb polluants mesurés et réglementés pour leurs effets sur la santé
- Paris -> 2 polluants caractèristiques
-->

---

<!-- _class: features compact -->
<!-- _header: "MVP - Démarche - choix du polluant" -->
<!-- _footer: 'Source : [Notebook 001 — exploration des données Geod’air](https://github.com/bessonm/air-quality-prediction/blob/test/notebooks/eda/001-analyse_no2_pm25_2015_2026_paris.ipynb)' -->

# Pourquoi réduire à un seul polluant ?

| NO₂ | PM2.5 |
|---|---|
| Réseau plus stable | Réseau évolutif |
| Historique fourni depuis 2015 | Paris Centre → Les Halles en 2019, puis ajout de Paris 18e en 2022 |

> **Décision :** NO₂ uniquement pour privilégier la continuité historique des mesures 

<!--
1'30 - 2'
- PM2.5 : rupture de composition
- Paris : périmètre maîtrisé
- !! Historique brut != pas juste mesures valides
-->

---

<!-- _class: features compact -->
<!-- _header: "MVP - Démarche - choix des stations" -->
<!-- _footer: 'Sources : [Notebook 001](https://github.com/bessonm/air-quality-prediction/blob/test/notebooks/eda/001-analyse_no2_pm25_2015_2026_paris.ipynb) · [Coordonnées des stations](https://bessonm.github.io/air-quality-prediction/arch/physic/)' -->

![bg right:43% 94%](assets/generated/paris-stations.png)

# Comment choisir les stations de mesures ?

| Moyenne (µg/m³) | NO₂ |
|---|---:|
| Fond urbain | 27,3 |
| Périphérique Est | 54,0 |
| Écart relatif | **+98 %** |


> **Décision 1:** Stations de fond pour limiter l’influence immédiate d’un axe routier 
> **Décision 2:** 4 stations réparties avec un volume de données proche (104K lignes) 

<!--
2' - 2'30
- Contraste local du NO₂
- Quatre secteurs, pas couverture uniforme
- Moyenne horaire / station -> Moyenne Jour / station -> Moyenne 4 stations
-->

---

<!-- _class: features compact -->
<!-- _header: "MVP - Démarche - Choix modèle de référence" -->
<!-- _footer: 'Sources : [Prophet](https://facebook.github.io/prophet/) · [Code d’évaluation](https://github.com/bessonm/air-quality-prediction/blob/test/src/air_quality_prediction/models/prophet_weather.py)' -->

# Quel modèle de référence ?

- **Baseline:** Persistance naïve
- **Prophet:**
  - Adapté Time Series et cycles (annuels,  hebdo)
  - Facile à interprété
  - Léger (CPU)
  - Extensible avec des regresseurs externes (météo)
- **Mean Absolute Error:**
  - Problème de régression, cible en valeur numérique continue
  - Facile à interpréter (même unité cible en µg/m³)

<!--
2'30 - 3'
- Persistance : référence naïve
- Deux Prophet pour isoler l'apport météo
- MAE : unité de la cible /  RMSE : grandes erreurs
-->

---

<!-- _class: features compact -->
<!-- _header: "MVP - Démarche - Régresseurs météo" -->
<!-- _footer: 'Sources : [Notebook 010 — corrélations](https://github.com/bessonm/air-quality-prediction/blob/test/notebooks/eda/010-analyse_correlation_meteo.ipynb) · [Données](https://bessonm.github.io/air-quality-prediction/data/)' -->

# Cinq variables météo pour expliquer les variations

| Variable quotidienne | Lien physique ou indirect avec le NO₂ |
|---|---|
| Vent moyen | Dispersion des émissions |
| Température moyenne | Chauffage bois et chimie atmosphérique |
| Pression moyenne au niveau de la mer | Stagnation possibles |
| Humidité relative moyenne | Masses d’air et conditions chimiques |
| Cumul des précipitations | "Lessivage" et dépôt indirect |

> **Décision :** 5 variables. Pertinence physique, disponibilité et compatibilité Météo-France / OpenMeteo

<!--
3' - 3'30
- Variables communes aux deux sources
- Corrélation Vent et température ressortent spearman/pearson
- != classement des cinq meilleures corrélations
-->

--- 
<!-- _class: cover -->

[**02 / DÉMONSTRATION ET RÉSULTATS**](http://ec2-15-237-138-59.eu-west-3.compute.amazonaws.com:8501)

<!--
3'30 - 3'45
- Historique et fraîcheur
- Prévision sans météo
- Prévision avec météo
- Versions des modèles
- Démo = fonctionnement, pas preuve statistique
-->

---

<!-- _class: features compact -->
<!-- _header: 'MVP - Résultats' -->
<!-- _footer: 'Source : [Manifeste des modèles MLflow](https://github.com/bessonm/air-quality-prediction/blob/test/artifacts/prophet_mlflow_aws/models.json)' -->

# La météo observée réduit la MAE de 29 %

![w:1000](assets/generated/mae-mvp.png)

**−29 %** sur Prophet seul 
**−23 %** sur la persistance

<!--
3'45 - 4
- Plus faible = meilleur
- Prophet seul moins bon que persistance
- !! Gain expérimental avec météo observée
-->

---

<!-- _class: cover -->

**03 / ARCHITECTURE**

## Du notebook à la production

<!--
4' - 4'05 s
-->

---

<!-- _class: features compact -->
<!-- _header: 'MVP - Architecture' -->
<!-- _footer: 'Sources : [Script d’entraînement](https://github.com/bessonm/air-quality-prediction/blob/test/scripts/train_prophet_models.py) · [Manifeste MLflow](https://github.com/bessonm/air-quality-prediction/blob/test/artifacts/prophet_mlflow_aws/models.json)' -->

# Entrainement et évaluation

```mermaid
flowchart LR
    A["01/2015 — 11/2025<br/>Entraînement local"] --> B["11/2025 — 11/2026<br/>Test : 360 jours"] --> C["MLflow<br/>Modèles et métriques"]
```

> **4 345 lignes sources − 75 exclues = 4 270 retenues** (ensemble du dataset)

- 10 années : observer plusieurs cycles saisonniers
- 360 jour de test: couvrir 1 cycle complet

<!--
4' - 4'35
- Séparation chronologique
- 360 dates communes après contrôles
- Pas de prévisions météo archivées dans le test
- MLflow : traçabilité
-->

---

<!-- _class: features compact -->
<!-- _header: 'MVP - Architecture' -->
<!-- _footer: 'Source : [Architecture physique — Data Engineering](https://bessonm.github.io/air-quality-prediction/arch/physic/)' -->

# Un ETL quotidien

```mermaid
flowchart LR
    A[Geod’air] --> C[ETL Python / Cron]
    B[Open-Meteo] --> C
    C --> D[(S3 brut)]
    D --> E[Nettoyage et agrégation]
    E --> F[Validation]
    F --> G[(Données publiées)]
```

| Contrôles | Règles principales |
|---|---|
| NO₂ | Validité, concentrations, doublons, révisions |
| Météo | Unités, complétude, fraîcheur à l’inférence |
| Publication NO₂ | Dates continues, pas d’imputation, version valide |

> En cas d’échec de publication NO₂, la dernière version valide reste disponible.

<!--
4'35 - 5'
- Collecte quotidienne
- Révisions Geod’air : fenêtre rejouée
- Validation avant publication
- Logs et rapports S3
-->

---

<!-- _class: features compact -->
<!-- _header: 'MVP - Architecture' -->
<!-- _footer: 'Source : [Architecture physique — Run](https://bessonm.github.io/air-quality-prediction/arch/physic/)' -->

# Architecture d'inférence

<img src="assets/run.png">

<!--
5' - 5'35 s
- EC2 unique / CPU / maîtrise coûts
- S3 persistant
- Deux contrats de serving distincts
- Observabilité existante, pas alertes
-->

---

<!-- _class: cover -->

**04 / PERSPECTIVES**

<!--
5'45 s
-->

---

<!-- _class: features compact -->
<!-- _header: 'MVP - Conclusion' -->
<!-- _footer: 'Sources : [Manifeste MLflow](https://github.com/bessonm/air-quality-prediction/blob/test/artifacts/prophet_mlflow_aws/models.json) · [Architecture physique](https://bessonm.github.io/air-quality-prediction/arch/physic/)' -->

# Limites et prochaines étapes

| Limite actuelle | Prochaine étape |
|---|---|
| Test avec météo observée | Backtest avec prévisions archivées |
| Covid, parc automobile, politiques de circulation | Comparer les profondeurs d’entraînement |
| Couverture variable des stations (PM2.5) | Sensibilité au panel et seuil de couverture |
| Un seul polluant, un seul horizon | PM2.5, J+2/J+3 et modèles comparés à protocole commun |
| Entraînement et déploiement manuels | CI/CD -> Pipeline d’entraînement et provisionning (TF) |
| Absence d’alerting et de suivi des erreurs réelles | Historiser les prédictions, superviser et alerter |

**Gain expérimental démontré, gain opérationnel à confirmer**

<!--
5'45 - 6'30
- Priorité : météo réellement prévue
- Tester la robustesse temporelle
- Automatiser sans surdimensionner
-->

---

<!-- _class: cover -->
<!-- _header: '' -->
<!-- _footer: '' -->

# Merci !

## Questions ?

[Application](http://ec2-15-237-138-59.eu-west-3.compute.amazonaws.com:8501/weather) · [Documentation](https://bessonm.github.io/air-quality-prediction/) · [GitHub](https://github.com/bessonm/air-quality-prediction)

<!--
5 s
- Résultat expérimental
- MVP fonctionnel
-->

---

<!-- _class: cover -->
<!-- _header: '' -->

# Annexes

---

<!-- _class: features compact -->
<!-- _footer: 'Source : [Architecture physique — observabilité et compromis](https://bessonm.github.io/air-quality-prediction/arch/physic/)' -->

# Observabilité et industrialisation

| Existant | À construire |
|---|---|
| Logs et rapports ETL dans S3 | Alertes automatiques |
| Santé et latence API | Supervision centralisée |
| Fraîcheur et versions | Historisation et mesure des erreurs réelles |
| MLflow et Docker Compose | Promotion contrôlée, rollback, CI/CD |

- 1 seule instance EC2 (pas HA/FT ni scaling auto)

---

<!-- _class: features compact -->
<!-- _footer: 'Source : [Data cards](https://bessonm.github.io/air-quality-prediction/data/) · [Open-Meteo CC BY 4.0](https://open-meteo.com/en/licence)' -->

# Harmonisation Météo-France / Open-Meteo

| Météo-France | Open-Meteo | Agrégation | Unité |
|---|---|---|---|
| T | temperature_2m | Moyenne | °C |
| U | relative_humidity_2m | Moyenne | % |
| FF | wind_speed_10m | Moyenne | m/s |
| RR1 | precipitation | Somme | mm |
| PMER | pressure_msl | Moyenne | hPa |

Dates UTC, mêmes variables et unités
Observations != prévisions

---

<!-- _class: features compact -->
<!-- _footer: 'Source : [Architecture physique — Geodair](https://bessonm.github.io/air-quality-prediction/arch/physic/)' -->

# Contrôles ETL — Geod’air

| Étape | Règles |
|---|---|
| Ingestion | Export non vide, colonnes et dates attendues |
| Transformation | Quatre stations, validité = 1, valeurs finies ≥ 0 |
| Révisions | Export récent prioritaire, doublons identiques supprimés |
| Agrégation | Moyenne horaire puis journalière, couverture calculée |
| Publication | ≥ 30 jours, dates uniques et continues, journée courante exclue |
| Version | Pas de recul, SHA-256, pointeur latest après validation |

Aucune imputation ; aucun seuil minimal horaire NO₂. Fenêtre de révision : six jours avant la dernière observation.

---

<!-- _class: features compact -->
<!-- _footer: 'Source : [Architecture physique — météo](https://bessonm.github.io/air-quality-prediction/arch/physic/)' -->

# Contrôles météo — Open-Meteo

| Contrôle | Règle |
|---|---|
| Structure | UTC, dates uniques, unités harmonisées |
| Complétude | 100 % des heures et variables du jour cible |
| Température / humidité | −60 à 60 °C / 0 à 100 % |
| Vent / pluie | 0 à 100 m/s / 0 à 1 000 mm |
| Pression mer | 850 à 1 100 hPa |
| Fraîcheur et cible | ≤ 24 h, J+1 UTC, aucune imputation |

Si la météo est invalide, incomplète ou périmée : prédiction météo refusée. Le modèle sans météo ne dépend pas des prévisions météo.

---

<!-- _class: features compact -->
<!-- _footer: 'Source : [Manifeste MLflow](https://github.com/bessonm/air-quality-prediction/blob/test/artifacts/prophet_mlflow_aws/models.json)' -->

# Résultats détaillés et protocole

| Modèle | MAE | RMSE |
|---|---:|---:|
| Persistance | 5,89 | 8,03 |
| Prophet sans météo | 6,41 | 8,42 |
| Prophet avec météo | **4,53** | **5,91** |

360 journées communes, µg/m³.

Train : 01/01/2015 – 21/11/2025. Test : 25/11/2025 – 23/11/2026.

Limites : 
  - météo observée du jour cible
  - Montsouris ≠ maille
  - Manifeste `git_dirty=true` : reproductibilité exacte conditionnée à la conservation des modifications locales et du dataset

---

<!-- _class: features compact -->
<!-- _footer: 'Source : [Architecture physique](https://bessonm.github.io/air-quality-prediction/arch/physic/) · [Compose](https://github.com/bessonm/air-quality-prediction/blob/test/compose.mlflow.yaml)' -->

# MLflow : suivi, registre et serving séparés

```mermaid
flowchart LR
    T[Training local] --> R[Tracking / Registry]
    R <--> DB[(SQLite persistant)]
    T --> S[(Artefacts S3)]
    R --> A[Serving baseline]
    R --> B[Serving météo]
    S --> A
    S --> B
    F[FastAPI] -->|Date| A
    F -->|Date et météo| B
```

---

<!-- _class: features compact -->
<!-- _footer: 'Source : [Notebook 010](https://github.com/bessonm/air-quality-prediction/blob/test/notebooks/eda/010-analyse_correlation_meteo.ipynb)' -->

# Corrélations exploratoires Pearson et Spearman

| Variable MVP | Pearson | Spearman | Retard (jours) |
|---|---:|---:|---:|
| Température moyenne | −0,405 | −0,432 | 2 |
| Vent moyen | −0,433 | −0,426 | 0 |
| Humidité moyenne | +0,251 | +0,277 | 13 |
| Pression mer | +0,251 | +0,255 | 1 |
| Précipitations | −0,089 | −0,119 | 0 |

Maximum absolu de Spearman parmi les lags 0–30 ; Pearson au même lag. Les retards ne correspondent pas aux entrées du Prophet déployé. Corrélation ≠ causalité ni apport individuel démontré.
