```mermaid
flowchart TB

    subgraph SOURCES["Sources de données"]
        GEO["Geod'air<br/>Observations NO₂"]
        HIST["Météo-France<br/>Observations météorologiques"]
        FORECAST["Open-Meteo<br/>Prévisions météorologiques"]
    end

    subgraph TRAINING["Entraînement hors ligne — Manuel"]
        DATA["Préparation du dataset historique"]
        TRAIN["Entraînement et évaluation<br/>MAE / RMSE"]
        REGISTRY[("Registre des modèles")]
    end

    subgraph DAILY["Actualisation quotidienne — Automatique"]
        CRON["Planification"]
        ETL["Collecte, transformation<br/>et validation"]
        NO2[("Observations NO₂")]
        WEATHER[("Prévisions météo<br/>J+1 à J+7")]
    end

    subgraph INFERENCE["Inférence en production — À la demande"]
        API["Service de prédiction"]
        M1["Prophet sans météo"]
        M2["Prophet avec météo"]
        UI["Interface utilisateur"]
        USER(["Utilisateur"])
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
    WEATHER -->|Sélection J+1| API

    API <-->|Date cible| M1
    API <-->|Date cible et météo prévue| M2
    API <--> UI
    UI <--> USER

    classDef source fill:#F1F5F9,stroke:#64748B,color:#334155
    classDef data fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    classDef ml fill:#EDE9FE,stroke:#7C3AED,color:#4C1D95
    classDef app fill:#DCFCE7,stroke:#16A34A,color:#14532D

    class GEO,HIST,FORECAST,CRON source
    class DATA,ETL,NO2,WEATHER data
    class TRAIN,REGISTRY,M1,M2 ml
    class API,UI,USER app
```