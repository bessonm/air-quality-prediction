```mermaid
flowchart TB

    subgraph SOURCES["Sources de données"]
        GEO["Geod'air<br/>Observations NO₂"]
        HIST["Open-Meteo<br/>Météo historique observée"]
        FORECAST["Open-Meteo<br/>Prévisions météorologiques"]
    end

    subgraph TRAINING["Entraînement hors ligne"]
        DATA["Préparation du dataset historique"]
        TRAIN["Entraînement et évaluation"]
        REGISTRY[("Registre des modèles")]
    end

    subgraph DAILY["Actualisation quotidienne"]
        CRON["Planification"]
        ETL["Collecte et validation"]
        NO2[("Observations NO₂")]
        WEATHER[("Prévisions météo J+1")]
    end

    subgraph INFERENCE["Inférence en production"]
        API["Service de prédiction"]
        M1["Prophet sans météo"]
        M2["Prophet avec météo"]
        UI["Interface utilisateur"]
    end

    GEO --> DATA
    HIST --> DATA
    DATA --> TRAIN
    TRAIN --> REGISTRY

    CRON -.-> ETL
    GEO --> ETL
    FORECAST --> ETL
    ETL --> NO2
    ETL --> WEATHER

    REGISTRY --> M1
    REGISTRY --> M2

    NO2 --> API
    WEATHER --> API

    API <-->|Date cible| M1
    API <-->|Date cible et météo prévue| M2
    API <--> UI

    classDef source fill:#F1F5F9,stroke:#64748B,color:#334155
    classDef data fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    classDef ml fill:#EDE9FE,stroke:#7C3AED,color:#4C1D95
    classDef app fill:#DCFCE7,stroke:#16A34A,color:#14532D

    class GEO,HIST,FORECAST,CRON source
    class DATA,ETL,NO2,WEATHER data
    class TRAIN,REGISTRY,M1,M2 ml
    class API,UI app

```