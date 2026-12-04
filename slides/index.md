---
marp: true
theme: aifs
size: 16:9
paginate: true
header: "AIFS / Air Quality Prediction"
footer: "MVP — Prévision du NO₂ à Paris"
title: "Air Quality Prediction — Demo Day"
description: "Prévision de pollution atmosphérique"
author: "Équipe projet AIFS"
lang: fr
---
<!-- _class: features -->

# Prédiction de la qualité de l'air

## La météo permet-elle d'améliorer les prédictions ?

| NO₂ | PM2.5 |
|:---|:---|
| Gaz issu des combustions | Particules fines |
| Trafic, chauffage, industrie | Combustion, abrasion, formation secondaire |
| Pollution davantage locale | Transport sur de longues distances |

**Objectif : anticiper les concentrations à J+1.**

<!--
Andrea — 40 s — Cumul 0:40

Nous avons étudié deux polluants atmosphériques :
le dioxyde d'azote, principalement associé aux
combustions, et les particules fines PM2.5.

Ces polluants présentent des dynamiques différentes,
notamment en matière de dispersion.

Notre objectif est de déterminer dans quelle mesure
la météo améliore leur prévision, puis de proposer
une application permettant d'anticiper les concentrations.
-->

---

<!-- _class: features compact -->

# Données et périmètre du MVP

| Source | Données |
|:---|:---|
| Geod'air | Concentrations historiques |
| Météo-France | Météo observée à Montsouris |
| Open-Meteo | Prévisions météorologiques |

- Quatre stations parisiennes de fond urbain.
- Historique 2015–2026.
- Agrégation horaire puis journalière.

**MVP : concentration moyenne de NO₂ à Paris à J+1.**

<!--
Mael — 20 s — Cumul 1:00

Nous avons retenu quatre stations de fond parisiennes
pour leur continuité historique.

Les concentrations sont agrégées quotidiennement
et associées aux données météorologiques.

Pour le MVP, nous nous concentrons sur le NO₂
à Paris et sur un horizon de prévision d'une journée.
-->

---

<!-- _class: features compact -->

# MVP — De la donnée à la prédiction

| Modèle | Principe |
|:---|:---|
| Persistance | Dernière concentration observée |
| Prophet | Tendances et saisonnalités |
| Prophet + météo | Ajout de cinq régresseurs |

## Démonstration Streamlit

[Ouvrir l'application](http://ec2-15-237-138-59.eu-west-3.compute.amazonaws.com:8501/weather)

**Prévision du NO₂ à J+1, avec et sans météo.**

<!--
Mael — 35 s — Cumul 1:35

Pour notre MVP, nous utilisons Prophet, un modèle
de séries temporelles léger et adapté au déploiement.

Nous disposons d'une version avec météo et d'une
version sans météo, comparées à la persistance.

DEMONSTRATION :
- Montrer l'historique.
- Afficher la prévision sans météo.
- Afficher la prévision avec météo.

La démonstration montre le fonctionnement du produit.
L'évaluation scientifique est présentée ensuite.
-->

---
<!-- _class: cnn -->
<!-- _footer: "Air Quality Prediction · Analyse exploratoire" -->

<style scoped>
section {
    padding: 45px 60px;
}
h1 {
    font-size: 36px;
    margin: 0 0 10px 0;
}
p {
    margin: 5px 0;
    text-align: center;
    font-size: 23px;
}
</style>

# Corrélations et intégration de la météo

![h:480](assets/weather-correlations.png)

**Vent · Température · Pression · Humidité · Précipitations**

<!--
Stephan — 25 s — Cumul 2:00

Nous avons étudié les corrélations de Pearson
et de Spearman entre les concentrations de
polluants et les variables météorologiques.

Ces résultats, associés aux mécanismes physiques,
ont orienté la sélection des variables intégrées
dans nos modèles.
-->

---

<!-- _class: features compact -->

# La météo améliore les prédictions

![w:1000](assets/mae-mvp.svg)

**−29 % vs Prophet seul · −23 % vs persistance**

*360 journées communes — météo observée.*

<!--
Rayane — 25 s — Cumul 2:25

Nous avons comparé les deux versions de Prophet
sur 360 journées communes.

L'ajout de la météo réduit la MAE de 6,41 à 4,53
microgrammes par mètre cube, soit un gain de 29 %.

Le modèle dépasse également la persistance de 23 %.

Cela valide l'intérêt prédictif de la météo observée.
Le gain avec la météo prévue reste à confirmer.
-->

---

<!-- _class: features compact -->

# Pipeline ETL — Automatisation des données

![w:1000](assets/etl-quotidien.svg)

**Collecte · Transformation · Validation · Publication**

*Exécution quotidienne et stockage AWS S3.*

<!--
Stephan — 25 s — Cumul 2:50

Pour alimenter automatiquement notre application,
nous avons développé un pipeline ETL quotidien.

Il récupère les nouvelles mesures et prévisions,
traite les doublons et les révisions, harmonise
les données et contrôle leur qualité.

Les données sont stockées dans S3 selon les
différentes étapes de transformation.

Seules les données validées sont publiées.
-->

---

<!-- _class: features compact -->

# Architecture et déploiement

![w:1000](assets/deploiement.svg)

**Entraînement manuel · ETL automatique · Inférence à la demande**

<!--
Mael — 25 s — Cumul 3:15

Notre architecture sépare trois cycles de vie :
les données, les modèles et l'inférence.

Les modèles sont entraînés localement et versionnés
avec MLflow.

L'application est hébergée sur AWS EC2 et les
services sont orchestrés avec Docker Compose.

FastAPI expose les prédictions à Streamlit,
tandis que S3 centralise les données et artefacts.
-->

---


<!-- _class: features compact -->
<!-- _footer: "NO₂ à J+1 · MAE en µg/m³ · Expérimentation non déployée" -->

<style scoped>
section {
    padding: 55px 70px;
    justify-content: flex-start;
}
h1 {
    font-size: 40px;
    margin: 0 0 15px 0;
}
table {
    display: table;
    width: 100%;
    font-size: 23px;
    margin: 5px 0;
}
th, th strong {
    color: white !important;
}
th, td {
    padding: 6px 15px;
}
p {
    margin: 5px 0;
    text-align: center;
}
</style>

# Expérimentation — Prophet + XGBoost

| Prophet | XGBoost |
|:---|:---|
| Tendances et saisonnalités | Apprentissage des résidus |
| Prédiction initiale | Correction de la prédiction |

$$
\hat{y}_{t+1} =
\hat{y}_{t+1}^{Prophet}
+
\hat{r}_{t+1}^{XGBoost}
$$

![h:250](assets/mae-hybride.svg)

**L'ajout de la météo réduit l'erreur de prédiction de près de 39 %.**

<!--
Rayane — 50 s — Cumul 4:05

Prophet modélise les tendances et les saisonnalités.
XGBoost apprend ensuite à corriger ses erreurs.

La prédiction finale combine ces deux approches.

L'ajout de la météo réduit la MAE de 4,86 à 2,97,
soit une diminution de 38,9 %.

Le modèle réduit également l'erreur de 47,8 %
par rapport à la persistance.

Cette architecture expérimentale constitue une
piste d'amélioration du MVP.
-->

---

# Expérimentation — CNN-LSTM

```text
 Historique ──→ CNN 1D ──→ LSTM ──→ Prédiction
                 Motifs     Mémoire      J+1
```

| CNN | LSTM |
|:---|:---|
| Extraction des motifs locaux | Dépendances temporelles |

| Persistance | Sans météo | Avec météo | + Optuna |
|---:|---:|---:|---:|
| 5,54 | 5,02 | 4,89 | **4,79** |

**−13,6 % vs persistance après optimisation.**

*NO₂ — MAE en µg/m³ — Expérimentation non déployée.*

<!--
Stephan — 35 s — Cumul 4:40

Nous avons également développé un modèle de Deep
Learning adapté aux séries temporelles.

Le CNN extrait les motifs locaux du signal,
tandis que le LSTM apprend les dépendances
dans le temps.

Nous avons sélectionné les fenêtres temporelles,
intégré les variables météorologiques, puis optimisé
les hyperparamètres avec Optuna.

La MAE finale atteint 4,79 contre 5,54 pour
la persistance, soit une réduction de près de 14 %.
-->

---

<!-- _class: features compact -->

<style scoped>
table {
    display: table;
    width: 100%;
    font-size: 25px;
}
th, th strong {
    color: white !important;
}
th, td {
    padding: 18px;
}
h1 {
    margin-bottom: 30px;
}
p {
    margin: 20px 0;
}
</style>

# Conclusion et perspectives

**La météo observée réduit de 29 % l'erreur de prédiction du MVP.**

| Réalisations | Perspectives |
|:---|:---|
| Application fonctionnelle et déployée | Validation avec la météo prévue |
| Pipeline ETL automatisé | Monitoring et industrialisation |
| Deux architectures hybrides évaluées | Benchmark commun et déploiement |

## Merci pour votre attention !

<!--
Andrea — 30 s — Cumul 5:10

Nos résultats confirment l'intérêt de la météo
pour la prévision de la pollution atmosphérique.

Nous avons développé une application fonctionnelle,
alimentée par un pipeline automatisé.

Nos expérimentations avancées constituent
des pistes concrètes d'amélioration.

La prochaine étape sera de valider ces résultats
en conditions opérationnelles.

Merci pour votre attention.
-->
---

<!-- _class: cover -->
<!-- _paginate: false -->
<!-- _header: "" -->

# Annexes

## Exploration · Modélisation · Data Engineering

---

<!-- _class: features compact -->

# Choix des polluants

| Polluant | Décision |
|:---|:---|
| NO₂ | Marqueur de pollution urbaine |
| PM2.5 | Dynamique complémentaire |
| PM10 | Hors périmètre |
| O₃ | Dynamique photochimique différente |

- NO₂ : atteintes respiratoires.
- PM2.5 : atteintes respiratoires et cardiovasculaires.

---

<!-- _class: features -->

# Influence du trafic local

| Concentrations historiques | NO₂ | PM2.5 |
|:---|---:|---:|
| Fond urbain | 27,3 | 12,1 |
| Périphérique Est | 54,0 | 14,7 |
| Écart relatif | **+98 %** | **+21 %** |

*Concentrations en µg/m³.*

Le NO₂ présente un contraste local plus marqué.

---

<!-- _class: features compact -->

# Sélection des stations

- Paris : réseau de mesures et périmètre maîtrisable.
- NO₂ : quatre stations de fond urbain.
- Environ 104 000 lignes historiques par station.
- PM2.5 : évolution du réseau de stations.

| PM2.5 | Disponibilité |
|:---|:---|
| Paris Centre | Jusqu'en 2019 |
| Les Halles | Depuis 2019 |
| Paris 18e | Depuis 2022 |

---

<!-- _class: features compact -->

# Agrégation spatiale et temporelle

| Exemple à 10 h | Paris 18e | Paris 12e | Paris 13e | Paris 7e |
|:---|---:|---:|---:|---:|
| NO₂ | 20 | 24 | 24 | 28 |

**Moyenne horaire : 24 µg/m³.**

Concentration journalière = moyenne des heures disponibles.

- Moyenne non pondérée.
- Disponibilité variable des stations.
- Pics horaires masqués par l'agrégation.

*Exemple illustratif.*

---

<!-- _class: features compact -->

# Choix des sources météorologiques

![w:1000](assets/sources-meteo.svg)

**Météo-France : observations historiques.**

**Open-Meteo : prévisions pour l'inférence.**

---

<!-- _class: features compact -->

# Les cinq variables du MVP

| Variable quotidienne | Lien physique |
|:---|:---|
| Vitesse moyenne du vent | Dispersion |
| Température moyenne | Chauffage et réactions chimiques |
| Pression atmosphérique | Stagnation possible |
| Humidité relative | Conditions atmosphériques |
| Cumul des précipitations | Dépôt et dispersion |

---

<!-- _class: features compact -->

# Protocole commun du MVP

![w:1000](assets/protocole.svg)

**2015–2025 : entraînement**

**2025–2026 : 360 journées communes de test**

<!--
Dates effectives :
Train : 01/01/2015 au 21/11/2025.
Test : 25/11/2025 au 23/11/2026.

Modèles figés.
Persistance supposant la veille disponible.
Météo observée lors du test.
-->

---

<!-- _class: features -->

# Fonctionnement de Prophet

$$
y(t) = g(t) + s(t) + h(t) + \epsilon_t
$$

- g(t) : tendance.
- s(t) : saisonnalités.
- h(t) : effets calendaires éventuels.
- Régresseurs supplémentaires : météo.

**Modèle additif adapté aux séries temporelles.**

---

<!-- _class: features -->

# Fonctionnement de XGBoost

- Ensemble d'arbres de décision.
- Construction séquentielle des arbres.
- Correction progressive des erreurs.
- Apprentissage de relations non linéaires.

Dans notre architecture, XGBoost apprend les résidus de Prophet.

$$
r_t = y_t - \hat{y}_t^{Prophet}
$$

---

<!-- _class: features compact -->

# Prophet + XGBoost — Benchmark

![w:1000](assets/mae-hybride.svg)

**−48 % vs persistance dans cette expérimentation.**

*Protocole distinct du MVP.*

---

<!-- _class: features compact -->

# Prophet + XGBoost — Résultats détaillés

| Modèle | NO₂ MAE |
|:---|---:|
| Persistance | 5,69 |
| Prophet | 6,25 |
| XGBoost | 5,19 |
| Prophet + XGBoost | 4,86 |
| XGBoost + météo | 4,14 |
| Prophet + XGBoost + météo | **2,97** |

*MAE en µg/m³.*

---

<!-- _class: cnn -->
<!-- _header: "Annexes / Analyse exploratoire" -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# Analyse temporelle et fréquentielle

![w:510](assets/fft.png) ![w:510](assets/autocorrelation.png)

**Périodicités et dépendances temporelles**

Composante hebdomadaire du NO₂ et saisonnalité annuelle.

---

<!-- _class: cnn -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# FFT, Welch et autocorrélation

| Méthode | Objectif |
|:---|:---|
| FFT | Identifier les fréquences dominantes |
| Welch | Estimer la densité spectrale |
| Autocorrélation | Mesurer les dépendances temporelles |

$$
T = \frac{1}{f}
$$

**Identifier les cycles pour orienter le choix des fenêtres.**

---

<!-- _class: cnn -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# Architecture CNN-LSTM

```text
 Historique
     │
     ▼
 Conv1D + ReLU
     │
     ▼
 Conv1D + ReLU
     │
     ▼
    LSTM
     │
     ▼
   Dropout
     │
     ▼
 Couche linéaire ──→ Prédiction J+1
```

<!--
Architecture de référence :
Deux convolutions, 16 puis 32 canaux.
Kernel 3, stride 1, padding 1.
LSTM hidden size 32.
Dropout 0,2.
Sortie scalaire.
-->

---

<!-- _class: cnn -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# CNN — Extraction des caractéristiques

- Convolutions unidimensionnelles.
- Extraction de motifs locaux.
- Filtres appris pendant l'entraînement.
- Activation ReLU.
- Conservation de la dimension temporelle.

**Deux convolutions de taille 3 : champ réceptif de 5 pas.**

---

<!-- _class: cnn -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# LSTM — Apprentissage temporel

- État caché et mémoire interne.
- Porte d'oubli.
- Porte d'entrée.
- Porte de sortie.

$$
c_t = f_t \odot c_{t-1} + i_t \odot \tilde{c}_t
$$

$$
h_t = o_t \odot \tanh(c_t)
$$

**Apprentissage des dépendances dans le temps.**

---

<!-- _class: cnn -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# Sélection des fenêtres temporelles

| Polluant | Fenêtre multivariée retenue |
|:---|---:|
| NO₂ | 30 jours |
| PM2.5 | 7 jours |

- Comparaison de plusieurs fenêtres.
- Sélection sur les données de validation.
- Évaluation finale sur le jeu de test.

**Une fenêtre adaptée à chaque dynamique.**

---

<!-- _class: cnn -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# Préparation des données CNN-LSTM

```text
Séries temporelles
       ↓
Séparation chronologique
       ↓
Normalisation
       ↓
Fenêtres glissantes
       ↓
Tenseurs PyTorch
```

**Dimensions : batch × fenêtre × variables**

Normalisation ajustée sur les données d'entraînement.

---

<!-- _class: cnn -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# Intégration de la météo

![w:900](assets/weather-correlations.png)

**Pearson · Spearman · Sélection des variables**

---

<!-- _class: cnn -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# Passage au modèle multivarié

![w:850](assets/cnn-weather.png)

**Historique des concentrations et variables météorologiques.**

---

<!-- _class: cnn -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# Entraînement du CNN-LSTM

- PyTorch.
- Fonction de perte MSE.
- Optimiseur Adam.
- Early stopping.
- Sauvegarde des poids du meilleur modèle.

$$
MSE = \frac{1}{n}\sum_{i=1}^{n}(y_i-\hat{y}_i)^2
$$

---

<!-- _class: cnn -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# Optimisation avec Optuna

**Recherche automatisée des hyperparamètres**

| Hyperparamètre | Rôle |
|:---|:---|
| Learning rate | Vitesse d'apprentissage |
| CNN channels | Capacité d'extraction |
| Kernel size | Taille des motifs |
| Hidden size | Capacité du LSTM |
| Dropout | Régularisation |
| Batch size | Taille des lots |

**Suivi des expérimentations avec MLflow.**

---

<!-- _class: cnn -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# CNN-LSTM — Benchmark NO₂

![w:1000](assets/mae-cnn.svg)

**Météo puis optimisation des hyperparamètres.**

---

<!-- _class: cnn -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# CNN-LSTM — Résultats détaillés

| Modèle | NO₂ | PM2.5 |
|:---|---:|---:|
| Persistance | 5,5414 | 3,1593 |
| CNN-LSTM univarié | 5,0239 | 3,0630 |
| CNN-LSTM multivarié | 4,8877 | 2,9525 |
| CNN-LSTM optimisé | **4,7851** | **2,8445** |

*MAE en µg/m³ — Notebook 014.*

**620 prédictions NO₂ · 669 prédictions PM2.5**

---

<!-- _class: cnn -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# Prévisions multi-horizons

- Prévision récursive jusqu'à J+7.
- Réutilisation des prédictions dans les fenêtres.
- Comparaison à la persistance.
- Intervalles d'incertitude empiriques.

**Limite : accumulation des erreurs avec l'horizon.**

*Expérimentations non déployées.*

---

<!-- _class: features compact -->

# Synthèse des expérimentations

| Modèle | Persistance | Sans météo | Avec météo | Gain météo |
|:---|---:|---:|---:|---:|
| Prophet | ≈5,88 | 6,41 | 4,53 | −29,3 % |
| Prophet + XGBoost | 5,69 | 4,86 | 2,97 | −38,9 % |
| CNN-LSTM | 5,54 | 5,02 | 4,89 | −2,7 % |
| CNN-LSTM + Optuna | — | 5,13* | 4,79 | −6,7 %* |

*NO₂ à J+1 — MAE en µg/m³.*

*Protocoles distincts. Dernière ligne : comparaison indicative entre benchmarks.*

<!--
Le CNN-LSTM univarié optimisé provient de l'ancien
benchmark de 692 journées, contre 620 pour le
multivarié optimisé.

La persistance Prophet est approximée à partir
du gain annoncé dans la présentation du MVP.

Ne pas établir de classement global des modèles
à partir de ce tableau.
-->

---

<!-- _class: features compact -->

# Métriques d'évaluation

| Métrique | Interprétation |
|:---|:---|
| MAE | Erreur absolue moyenne |
| MSE | Erreur quadratique moyenne |
| RMSE | Racine de la MSE |
| R² | Performance relative à la moyenne |

$$
MAE = \frac{1}{n}\sum_{i=1}^{n}|y_i-\hat{y}_i|
$$

**Persistance : référence naïve.**

---

<!-- _class: features compact -->

# Pipeline ETL — Architecture détaillée

![w:1000](assets/etl-quotidien.svg)

- Acquisition incrémentale.
- Gestion des révisions.
- Validation avant publication.

---

<!-- _class: features compact -->

# Organisation du stockage S3

```text
S3
├── raw/
│   ├── geodair/
│   ├── meteofrance/
│   └── openmeteo/
├── staging/
│   ├── pollution/
│   ├── weather_observed/
│   └── weather_forecast/
├── curated/
├── metadata/
├── artifacts/
└── logs/
```

---

<!-- _class: features compact -->

# Contrôles qualité

| Contrôle | Règle |
|:---|:---|
| Pollution | Validité = 1, valeurs finies et positives ou nulles |
| Doublons | Déduplication |
| Révisions | Priorité aux exports récents |
| Publication | Dates uniques et continues |
| Météo | Couverture complète des variables |
| Fraîcheur météo | Maximum 24 heures |

**Pas d'imputation des concentrations NO₂.**

---

<!-- _class: features compact -->

# Automatisation du pipeline

- Scripts Python.
- Acquisition incrémentale.
- Exécution quotidienne avec Cron.
- Arrêt en cas d'échec.
- Rapports et logs conservés dans S3.

**Script principal : `scripts/run_pipeline.py`**

---

<!-- _class: features compact -->

# Architecture physique

![w:1000](assets/deploiement.svg)

**AWS EC2 · S3 · Docker Compose · MLflow · FastAPI**

---

<!-- _class: features compact -->

# MLflow et gestion des modèles

| Composant | Fonction |
|:---|:---|
| Tracking | Suivi des expérimentations |
| Registry | Versionnement des modèles |
| Serving | Exécution des prédictions |
| SQLite | Métadonnées |
| S3 | Stockage des artefacts |

**Séparation de l'entraînement et de l'inférence.**

---

<!-- _class: features compact -->

# Observabilité

| Déjà en place | À construire |
|:---|:---|
| Logs ETL | Alertes automatiques |
| Rapports qualité | Supervision centralisée |
| Santé API | Suivi des erreurs réelles |
| Versions des modèles | Détection de dérive |
| Fraîcheur des données | Réentraînement contrôlé |

---

<!-- _class: features compact -->

# Industrialisation

![w:1000](assets/ci-cd.svg)

- CI/CD applicative.
- Provisioning automatisé.
- Sécurisation et déploiement contrôlé.

*Architecture cible — non implémentée.*

---

<!-- _class: features -->

# Limites scientifiques

- Météo observée différente de la météo prévue.
- Protocoles expérimentaux distincts.
- Disponibilité réelle des mesures à vérifier.
- Modèles figés pendant l'évaluation.
- Station météo différente de la maille de prévision.

**Priorité : benchmark commun en conditions opérationnelles.**

---

<!-- _class: cover -->
<!-- _paginate: false -->
<!-- _header: "" -->

# Merci !

[Application](http://ec2-15-237-138-59.eu-west-3.compute.amazonaws.com:8501/weather)

[Documentation](https://bessonm.github.io/air-quality-prediction/)

[Dépôt GitHub](https://github.com/bessonm/air-quality-prediction)
