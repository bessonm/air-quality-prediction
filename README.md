## Contexte et problématique

Dans quelle mesure les concentrations de polluants de l'air sont-elles prévisibles à partir de leur
historique, et quel est l'apport des données météorologiques sur cette prévision ?

Pour comprendre la pollution de l'air et ses impacts : https://www.ecologie.gouv.fr/politiques-publiques/polluants-lair-situation-impacts-encadrement

Pour comprendre la réglementation: https://www.geodair.fr/reglementation

## Documentation & présentation

- La documentation est accessible à l'adresse : [bessonm.github.io/air-quality-prediction](https://bessonm.github.io/air-quality-prediction/)
- La présentation est accessible ici :  [https://bessonm.github.io/air-quality-prediction/slides/](https://bessonm.github.io/air-quality-prediction/slides/)
    - [version pdf](https://bessonm.github.io/air-quality-prediction/slides/presentation.pdf)

# Objectifs

- Caractériser la couverture et la qualité des données disponibles
- Établir une référence fondée sur l'historique de pollution
- Mesurer l'apport de la météo

# Hypothèses

- L'historique de pollution contient un signal prédictif au-delà d'une référence naïve
- La météo apporte une information supplémentaire à cet historique
- Le gain éventuel varie selon le polluant et l'horizon de prévision
- Un gain obtenu avec une réanalyse météo ne garantit pas un gain avec des prévisions disponibles en conditions réelles

# Périmètre actuel du MVP

Le projet porte sur la prévision des concentrations quotidien de dioxyde d'azote (NO₂) à Paris.

Deux modèles Prophet sont comparés et déployés :

- Un modèle sans variables météorologiques.
- Un modèle intégrant cinq variables météorologiques.

Les modèles sont entraînés et évalués à partir des observations historiques de Geod'air et de Météo-France.

En production, les données météos utilisées pour l'inférence sont les prévisions à j+1 provenant d'Open-Meteo.

Les données sont actualisées quotidiennement par un pipeline ETL automatisé à 8 heures. Les modèles sont versionnés dans MLflow et accessibles à travers une API FastAPI et une interface Streamlit déployées sur AWS.

Les expérimentations sur les autres polluants et les autres architectures de modèles, notamment CNN-LSTM et XGBoost, sont pour l'instant encore en expérimentation dans des notebooks.
