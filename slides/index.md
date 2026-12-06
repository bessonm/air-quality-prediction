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

TODO
Slide sommaire
- Démarche et Périmètre du MVP
  - Limite géographique
  - Limite polluant
  - Données
  - Modèle
- Démo
- Architecture
  - Entrainement
  - ETL
  - Déploiement / Inférence

<!--
10 s
-->

---

<!-- _class: cover -->

TODO
Slide Démarche scientifique
<!--
2 s
-->

---

<!-- _class: features -->
<!-- _header: "MVP - Démarche" -->

# MVP - Choix du périmètre géographique

| Île-de-France | Vallée de l'Arve |
|---|---|
| Très urbanisée | Rural et industiel |
| Forte densité de population (20k hab./km²)| Faible densité de population (120 hab./km²)|
| Nombreuses stations (intra-muros) | Aucune station locale dans la vallée |

**Décision:** Paris

<!--
10 s
On a choisi une zone géographique intuitivement polluée. Où la pollution a un impact fort sur bcp d'habitant
On a hésité avec d'autres zone comme la vallée d'Arves réputée pour ses pics de pollution.
Mais on a vu dqu'elle n'avait pas directement station de mesure, donc on l'a écarté et on a retenu Paris pour le MVP
-->

---

<!-- _class: features -->
<!-- _header: "MVP - Démarche - Choix du périmètre géographique" -->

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

**Décision:** Paris

---

<!-- _class: features compact -->
<!-- _header: "MVP - Démarche" -->
<!-- _footer: 'Sources : [Geodair](https://www.geodair.fr/reglementation)' -->

# Qualité de l'air - Quels sont les principaux polluants ? 

| Polluant | Principales sources |
|---|---|
| PM10 / PM2.5 (particules fines) | **Chauffage bois**, **trafic**, agriculture |
| NO₂ (dioxydes d'azote) | **trafic** |
| SO₂ (dioxyde de soufre) | Industrie, raffineries |
| Ozone (O₃) | Formation secondaire (par réactions chimiques) |
| Ammoniac (NH₃) | Agriculture (95 %)|

**Décision :** PM2.5 & NO₂

<!--
15 s
Quand on parle de qualité de l'air, 
Il y a plusieurs polluants qui sont mesurés et réglementés pour leurs effets sur la santé.
Puisque nous avons choisi Paris, nous retenu les 2 polluants qui caratèrise le plus cette zone géographique
-->

---

<!-- _class: features compact -->
<!-- _header: "MVP - Démarche" -->
<!-- _footer: 'Source : [Notebook 001 — exploration des données Geod’air](https://github.com/bessonm/air-quality-prediction/blob/test/notebooks/eda/001-analyse_no2_pm25_2015_2026_paris.ipynb)' -->

# Pourquoi retenir le NO₂ pour le MVP ?

| NO₂ | PM2.5 |
|---|---|
| Quatre stations de fond : environ 104 000 lignes brutes chacune | Réseau de fond évolutif |
| Historique fourni depuis 2015 | Paris Centre → Les Halles en 2019 |
| Panel sélectionné fixe | Paris 18e ajouté en 2022 |

**Décision :** Privilégier la continuité historique du NO₂ pour le premier MVP.

<!--
25 s
- Historique brut, pas uniquement mesures valides
- PM2.5 : rupture de composition
- Paris : périmètre maîtrisé
-->

---

<!-- _class: features compact -->
<!-- _header: "MVP - Démarche" -->
<!-- _footer: 'Sources : [Notebook 001](https://github.com/bessonm/air-quality-prediction/blob/test/notebooks/eda/001-analyse_no2_pm25_2015_2026_paris.ipynb) · [Coordonnées des stations](https://bessonm.github.io/air-quality-prediction/arch/physic/) · [Contours Ville de Paris (ODbL)](https://opendata.paris.fr/explore/dataset/arrondissements/)' -->

![bg right:43% 94%](assets/generated/paris-stations.png)

# Pourquoi des stations de fond ?

| Moyenne (µg/m³) | NO₂ | PM2.5 |
|---|---:|---:|
| Fond urbain | 27,3 | 12,1 |
| Périphérique Est | 54,0 | 14,7 |
| Écart relatif | **+98 %** | +21 % |

Limiter l’influence immédiate d’un axe routier.

**Cible :** moyenne horaire des stations disponibles, puis moyenne journalière.

*Moyenne non pondérée ; couverture variable ; pas une mesure d’exposition individuelle.*

<!--
30 s
- Contraste local du NO₂
- Quatre secteurs, pas couverture uniforme
- Moyenne des stations puis des heures
- Composition variable
-->

---

<!-- _class: features compact -->
<!-- _header: "MVP - Démarche" -->
<!-- _footer: 'Sources : [Notebook 010 — corrélations](https://github.com/bessonm/air-quality-prediction/blob/test/notebooks/eda/010-analyse_correlation_meteo.ipynb) · [Données](https://bessonm.github.io/air-quality-prediction/data/)' -->

# Cinq variables météo pour expliquer les variations

| Variable quotidienne | Lien physique ou indirect avec le NO₂ |
|---|---|
| Vent moyen | Dispersion des émissions |
| Température moyenne | Chauffage et chimie atmosphérique |
| Pression moyenne au niveau de la mer | Régimes de stagnation possibles |
| Humidité relative moyenne | Masses d’air et conditions chimiques |
| Cumul des précipitations | Conditions de dispersion et dépôt indirect |

**Choix :** pertinence physique, disponibilité et compatibilité des sources. L’analyse exploratoire Pearson/Spearman (autre expérimentation) souligne notamment le vent et la température.

<!--
25 s
- Variables communes aux deux sources
- Vent et température ressortent
- Pas un classement des cinq meilleures corrélations
-->

---

<!-- _class: features compact -->
<!-- _header: "MVP - Démarche" -->
<!-- _footer: 'Sources : [Prophet](https://facebook.github.io/prophet/) · [Code d’évaluation](https://github.com/bessonm/air-quality-prediction/blob/test/src/air_quality_prediction/models/prophet_weather.py)' -->

# Choix du modèle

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
35 s
- Persistance : référence naïve
- Deux Prophet pour isoler l'apport météo
- MAE : unité de la cible /  RMSE : grandes erreurs
-->

--- 
<!-- _class: cover -->
<!-- _header: '' -->
<!-- _footer: '' -->

# Démonstration

[Ouvrir l’application](http://ec2-15-237-138-59.eu-west-3.compute.amazonaws.com:8501)

<!--
55 s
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
25 s
- Plus faible = meilleur
- Prophet seul moins bon que persistance
- Gain expérimental avec météo observée
-->

---

<!-- _class: cover -->

TODO
Slide Architecture
<!--
2 s
-->

---

<!-- _class: features compact -->
<!-- _header: 'MVP - Architecture' -->
<!-- _footer: 'Sources : [Script d’entraînement](https://github.com/bessonm/air-quality-prediction/blob/test/scripts/train_prophet_models.py) · [Manifeste MLflow](https://github.com/bessonm/air-quality-prediction/blob/test/artifacts/prophet_mlflow_aws/models.json)' -->

# Entrainement et évaluation

```mermaid
flowchart LR
    A["01/2015 — 11/2025<br/>Entraînement local"] --> B["11/2025 — 11/2026<br/>Test chronologique : 360 jours"] --> C["MLflow<br/>Modèles et métriques"]
```

**4 345 lignes sources − 75 exclues = 4 270 retenues** (ensemble du dataset)

- Dix ans : observer plusieurs cycles saisonniers.
- Environ un an de test : couvrir les quatre saisons, comparer sur les mêmes jours valides.
- Deux modèles figés ; persistance à J−1 ; météo du jour cible **observée**.

<!--
30 s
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

En cas d’échec de publication NO₂, la dernière version valide reste disponible.

<!--
30 s
- Collecte quotidienne
- Révisions Geod’air : fenêtre rejouée
- Validation avant publication
- Logs et rapports S3
-->

---

<!-- _class: features compact -->
<!-- _header: 'MVP - Architecture' -->
<!-- _footer: 'Source : [Architecture physique — cycles de vie et observabilité](https://bessonm.github.io/air-quality-prediction/arch/physic/)' -->

# Une architecture légère sur AWS

```mermaid
flowchart LR
    T[Entraînement local] --> M[MLflow Tracking / Registry]
    T --> S[(S3 données et artefacts)]
    subgraph EC2[EC2 t3.small / Docker Compose]
        M
        B[Serving sans météo]
        W[Serving avec météo]
        F[FastAPI] <--> U[Streamlit]
        F <--> B
        F <--> W
    end
    S --> B
    S --> W
    S --> F
```

**Entraînement manuel · ETL quotidien · Inférence à la demande**

Observabilité : logs ETL, qualité, santé et latence API, fraîcheur, versions et métriques MLflow. Pas d’alerting centralisé.

<!--
35 s
- EC2 unique / CPU / maîtrise coûts
- S3 persistant
- Deux contrats de serving distincts
- Observabilité existante, pas alertes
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
| Couverture variable des stations | Sensibilité au panel et seuil de couverture |
| Un polluant, un horizon | PM2.5, J+2/J+3 et modèles comparés à protocole commun |
| Entraînement et déploiement manuels | Pipeline d’entraînement, Terraform, CI/CD |
| Absence d’alerting et de suivi des erreurs réelles | Historiser les prédictions, superviser et alerter |

**Gain expérimental démontré ; gain opérationnel à confirmer.**

<!--
35 s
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

Justifications scientifiques · Qualité des données · Architecture

---

<!-- _class: features compact -->
<!-- _footer: 'Sources : [Documentation des données](https://bessonm.github.io/air-quality-prediction/data/) · [Open-Meteo Previous Runs](https://open-meteo.com/en/docs/previous-runs-api) · [Historical Forecast](https://open-meteo.com/en/docs/historical-forecast-api)' -->

# Trois sources ouvertes, deux usages météo

| Source | Usage | Licence |
|---|---|---|
| Geod’air | Concentrations mesurées | Ouverte 2.0 |
| Météo-France | Météo observée : train et test | Ouverte 2.0 |
| Open-Meteo | Météo prévue : inférence J+1 | CC BY 4.0 |

Les archives de prévisions à échéance fixe ne couvrent pas toute la période depuis 2015.

**Choix :** historique observé à Paris-Montsouris ; prévisions aux mêmes coordonnées pour l’inférence. **Limite :** observation ponctuelle ≠ maille prévue.

<!--
30 s
- Historique de dix ans recherché
- Montsouris confirmé dans le manifeste
- Entraînement et test observés
- Inférence prévue
-->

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



---

<!-- _class: features compact -->
<!-- _footer: 'Source : [Notebook 001](https://github.com/bessonm/air-quality-prediction/blob/test/notebooks/eda/001-analyse_no2_pm25_2015_2026_paris.ipynb)' -->

# Disponibilité des stations de fond

| Station NO₂ | Lignes brutes |
|---|---:|
| Paris 12e | 104 280 |
| Paris 13e | 104 232 |
| Paris 7e | 104 232 |
| Paris 18e | 104 136 |
| Stade Lenglen | 94 776 |
| Les Halles | 62 568 |
| Paris Centre | 41 424 |

Quatre historiques les plus fournis. Le volume brut ne garantit pas la disponibilité de chaque mesure valide.

---

<!-- _class: features compact -->
<!-- _footer: 'Source : [Documentation des données](https://bessonm.github.io/air-quality-prediction/data/)' -->

# Harmonisation Météo-France / Open-Meteo

| Météo-France | Open-Meteo | Agrégation | Unité |
|---|---|---|---|
| T | temperature_2m | Moyenne | °C |
| U | relative_humidity_2m | Moyenne | % |
| FF | wind_speed_10m | Moyenne | m/s |
| RR1 | precipitation | Somme | mm |
| PMER | pressure_msl | Moyenne | hPa |

Dates UTC, mêmes variables et unités ; observations et prévisions restent des informations distinctes. Open-Meteo : attribution CC BY 4.0, transformations à signaler.

---

<!-- _class: features compact -->
<!-- _footer: 'Source : [Architecture physique — Geod’air](https://bessonm.github.io/air-quality-prediction/arch/physic/)' -->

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

360 journées communes, µg/m³. Train : 01/01/2015–21/11/2025. Test : 25/11/2025–23/11/2026.

Limites : météo observée du jour cible, disponibilité de la veille supposée, fuseau Geod’air à confirmer, modèles figés, Montsouris ≠ maille. Manifeste `git_dirty=true` : reproductibilité exacte conditionnée à la conservation des modifications locales et du dataset.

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

Deux signatures et versions indépendantes. Chargement au démarrage ; pas de réentraînement automatique. Pas de preuve mesurée d’un gain RAM lié à cette séparation.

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

EC2 unique : pas de haute disponibilité ni de scaling automatique. Accès public HTTP pour la démonstration ; HTTPS et authentification à consolider.
