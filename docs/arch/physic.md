# System context

```mermaid
flowchart LR

    USER(["Utilisateur"])
    TEAM(["Équipe Data / ML"])

    SYSTEM["Air Quality Prediction<br/><br/>Consultation de l'historique<br/>et prévision du NO₂ à Paris"]

    GEO["Geod'air<br/>Observations de pollution"]
    MF["Météo-France<br/>Observations météorologiques"]
    OM["Open-Meteo<br/>Prévisions météorologiques"]

    USER <-->|Consulte et prédit| SYSTEM
    TEAM -->|Entraîne et administre| SYSTEM

    GEO -->|Observations NO₂| SYSTEM
    MF -->|Historique météo| SYSTEM
    OM -->|Prévisions météo J+1| SYSTEM

    classDef source fill:#F1F5F9,stroke:#64748B,color:#334155
    classDef system fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A,stroke-width:2px
    classDef actor fill:#DCFCE7,stroke:#16A34A,color:#14532D

    class GEO,MF,OM source
    class SYSTEM system
    class USER,TEAM actor
```

## Cycle de vie

```mermaid
flowchart LR

    DATA["Data Engineering<br/>Automatique · Quotidien"]

    ML["Training & Deployment<br/>Manuel · Ponctuel"]

    RUN["Run & Inference<br/>À la demande"]

    DATA -->|Données actualisées| RUN
    ML -->|Modèles versionnés| RUN

    classDef data fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    classDef ml fill:#EDE9FE,stroke:#7C3AED,color:#4C1D95
    classDef app fill:#DCFCE7,stroke:#16A34A,color:#14532D

    class DATA data
    class ML ml
    class RUN app
```


### Data Engineering

```mermaid
flowchart LR

    subgraph SOURCES["Sources externes"]
        GEO["Geod'air<br/>Observations NO₂"]
        METEO["Open-Meteo<br/>Prévisions météo"]
    end

    subgraph AWS["AWS — Paris"]

        subgraph EC2["EC2 — Ubuntu"]
            CRON["Cron<br/>Tous les jours"]

            subgraph DOCKER["Docker Compose"]
                ETL["ETL Python<br/>Conteneur temporaire"]
            end

            CRON -.->|Déclenche| ETL
        end

        subgraph S3["Amazon S3"]
            RAW[("Raw<br/>Données brutes")]
            CURATED[("Curated<br/>NO₂ journalier")]
            STAGING[("Staging<br/>Prévisions météo")]
            LOGS[("Logs et rapports ETL")]
        end

        ETL <-->|Lecture / écriture| RAW
        ETL --> CURATED
        ETL --> STAGING
        ETL --> LOGS
    end

    GEO -->|HTTPS| ETL
    METEO -->|HTTPS| ETL

    classDef source fill:#F1F5F9,stroke:#64748B,color:#334155
    classDef data fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A

    class GEO,METEO,CRON source
    class ETL,RAW,CURATED,STAGING,LOGS data
```

### Training & Deployment

```mermaid
flowchart LR

    DEV(["Data Scientist"])

    subgraph LOCAL["Poste local"]

        DATA[("Dataset historique<br/>NO₂ et météo observée")]

        TRAIN["Python / Prophet<br/>Entraînement"]

        EVAL["Évaluation comparative<br/>MAE / RMSE"]

        MANIFEST["Manifeste<br/>models.json"]

        DATA --> TRAIN
        TRAIN --> EVAL
        EVAL --> MANIFEST
    end

    subgraph AWS["AWS — Paris"]

        subgraph EC2["EC2 — Docker Compose"]

            TRACK["MLflow Tracking<br/>Model Registry"]

            DB[("SQLite<br/>Volume persistant")]

            CONFIG["Configuration<br/>des versions"]

            BASE["MLflow Serving<br/>Prophet sans météo"]

            WEATHER["MLflow Serving<br/>Prophet avec météo"]

            TRACK <--> DB

            CONFIG -.-> BASE
            CONFIG -.-> WEATHER

            TRACK -.->|Résolution des versions| BASE
            TRACK -.->|Résolution des versions| WEATHER
        end

        S3[("Amazon S3<br/>Artefacts des modèles")]

        S3 --> BASE
        S3 --> WEATHER
    end

    DEV -.->|Lance manuellement| TRAIN

    EVAL -->|Métriques et enregistrement<br/>Tunnel SSH| TRACK

    TRAIN -->|Publication des modèles| S3

    MANIFEST -->|Transfert SCP| CONFIG

    DEV -.->|Démarre les services via SSH| BASE
    DEV -.->|Démarre les services via SSH| WEATHER

    classDef source fill:#F1F5F9,stroke:#64748B,color:#334155
    classDef data fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    classDef ml fill:#EDE9FE,stroke:#7C3AED,color:#4C1D95

    class DEV source
    class DATA data
    class TRAIN,EVAL,TRACK,DB,S3,MANIFEST,CONFIG,BASE,WEATHER ml
```

### Run & Inference

```mermaid
flowchart LR

    USER(["Utilisateur<br/>Navigateur web"])

    subgraph AWS["AWS — Paris"]

        subgraph EC2["EC2 — t3.small"]

            subgraph DOCKER["Docker Compose"]

                UI["Streamlit<br/>Interface utilisateur"]

                API["FastAPI<br/>Service de prédiction"]

                BASE["MLflow Serving<br/>Prophet sans météo"]

                WEATHER["MLflow Serving<br/>Prophet avec météo"]

                UI <-->|HTTP| API

                API <-->|Date cible<br/>Prédiction NO₂| BASE

                API <-->|Date et météo prévue<br/>Prédiction NO₂| WEATHER

            end
        end

        subgraph S3["Amazon S3"]
            NO2[("Observations NO₂<br/>validées")]
            METEO[("Prévisions<br/>météorologiques")]
        end

        NO2 --> API
        METEO --> API

    end

    USER <-->|HTTP :8501| UI

    classDef data fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    classDef ml fill:#EDE9FE,stroke:#7C3AED,color:#4C1D95
    classDef app fill:#DCFCE7,stroke:#16A34A,color:#14532D

    class NO2,METEO data
    class BASE,WEATHER ml
    class USER,UI,API app
```