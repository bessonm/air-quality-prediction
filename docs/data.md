# Sources de données

Ce projet s'appuie sur des données de pollution atmosphérique, des observations météorologiques historiques et des prévisions météorologiques pour étudier la prédictibilité des concentrations de polluants à Paris.

Les observations historiques de Geod'air et de Météo-France sont utilisées pour l'entraînement et l'évaluation des modèles. Les prévisions météorologiques d'Open-Meteo sont utilisées lors de l'inférence en production.

## Geod'air — Données « temps réel » de mesure des concentrations de polluants atmosphériques réglementés 

- **Producteur :** [LCSQA et réseau des AASQA, dont Airparif.](https://www.data.gouv.fr/datasets/donnees-temps-reel-de-mesure-des-concentrations-de-polluants-atmospheriques-reglementes-1) 
- **Accès :** API Geod'air avec clé d'authentification (base nationale de données de qualité de l’air)
- **Documentation :** [https://www.geodair.fr/api-ext/swagger](https://www.geodair.fr/api-ext/swagger)
- **Données :** concentrations de NO₂ et PM2.5
- **Granularité :** Moyenne horaire
- **Périmètre :** Paris intra-muros, sélection de stations de fond urbain exploitées par Airparif
- **Licence :** [Licence Ouverte / Open Licence version 2.0](https://www.data.gouv.fr/pages/legal/licences/etalab-2-0)

??? warning "Limites"
    Couverture variable selon les stations et les polluants, données manquantes, mesures potentiellement invalides et représentativité géographique limitée.

## Météo-France — Données climatologiques de base - horaires 

- **Producteur :** Météo-France
- **Accès :** par département et par lots de période au format `csv.gz`, [data.gouv.fr](https://www.data.gouv.fr/datasets/donnees-climatologiques-de-base-horaires)
- **Documentation :** [meteo-france](https://confluence-meteofrance.atlassian.net/wiki/spaces/OpenDataMeteoFrance/pages/621510657/Donn+es+climatologiques#%F0%9F%95%B0%EF%B8%8F-Donn%C3%A9es-horaires)
- **Données :** cf. ci-après et [Champs horaires](api/meteo_france_descriptif_champs.md)
- **Granularité :** Données horaire
- **Périmètre :** Paris, station météorologique de référence Paris-Montsouris (code 75114001)
- **Licence :** [Licence Ouverte / Open Licence version 2.0](https://www.data.gouv.fr/pages/legal/licences/etalab-2-0)

??? info "Exemple de données"
    - Température sous abri instantanée (en °C et 1/10)
    - Température du point de rosée (en °C et 1/10)
    - Humidité relative (en %)
    - Quantité de précipitation tombée en 1 heure (en mm et 1/10)
    - Force du vent moyenné sur 10 mn, mesurée à 10 m (en m/s et 1/10)
    - Direction de la force du vent (en rose de 360)
    - Force maximale du vent instantané dans l’heure, mesurée à 10 m (en m/s et 1/10)
    - Pression mer, seulement pour les postes dont l’altitude est inférieure ou égale à 750 m (en hPa et 1/10)
    - Pression station (en hPa et 1/10)
    - Rayonnement global horaire en heure UTC (en J/cm2)
    - Insolation horaire en heure UTC (en mn)

## Open-Meteo — Données de prévisions météorologiques

- **Producteur :** [Open-Meteo](https://open-meteo.com/)
- **Accès :** API REST publique, sans clé d'authentification pour un usage non commercial
- **Documentation :** [Open-Meteo Weather Forecast API](https://open-meteo.com/en/docs)
- **Données :** cf. ci-après
- **Granularité :** Données horaires, agrégées quotidiennement en UTC
- **Périmètre :** Paris, coordonnées de référence de la station Paris-Montsouris (latitude 48.821667, longitude 2.337833)
- **Horizon temporel :** Prévisions de J+1 à J+7
- **Fréquence de collecte :** Quotidienne
- **Licence :** [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://open-meteo.com/en/license)

??? warning "Limites"
    Incertitude inhérente aux prévisions météorologiques, précision variable selon les conditions météorologiques et l'horizon de prévision, représentativité géographique limitée, différences potentielles avec les observations historiques de Météo-France utilisées pour l'entraînement des modèles.

??? info "Exemple de données"
    - Température de l'air à 2 m (en °C)
    - Température du point de rosée à 2 m (en °C)
    - Humidité relative à 2 m (en %)
    - Quantité de précipitations horaires (en mm)
    - Vitesse du vent à 10 m (en m/s)
    - Direction du vent à 10 m (en degrés)
    - Pression atmosphérique en surface (en hPa)
    - Pression atmosphérique au niveau de la mer (en hPa)

??? info "Utilisation dans le projet"
    Les prévisions météorologiques sont utilisées exclusivement lors de
    l'inférence du modèle Prophet avec météo.

    Les variables horaires sont agrégées quotidiennement afin d'obtenir
    les mêmes variables explicatives que celles utilisées lors de
    l'entraînement sur les observations historiques de Météo-France :

    - Température moyenne journalière (°C)
    - Humidité relative moyenne journalière (%)
    - Vitesse moyenne journalière du vent (m/s)
    - Cumul journalier des précipitations (mm)
    - Pression moyenne journalière au niveau de la mer (hPa)

    Bien que les prévisions soient collectées jusqu'à J+7, le MVP
    exploite uniquement les prévisions à J+1.

## Cohérence des données et harmonisation Meteo-France / Open Meteo

| Variable | Open-Meteo | Variable du modèle | Agrégation | Unité |
|---|---|---|---|---|
| Température | `temperature_2m` | `temperature_mean` | Moyenne | °C |
| Humidité | `relative_humidity_2m` | `humidity_mean` | Moyenne | % |
| Vitesse du vent | `wind_speed_10m` | `wind_speed_mean` | Moyenne | m/s |
| Précipitations | `precipitation` | `precipitation_sum` | Somme | mm |
| Pression au niveau de la mer | `pressure_msl` | `sea_level_pressure_mean` | Moyenne | hPa |