## System context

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

??? info "Contrôles de qualité des données météorologiques"

    Afin de garantir la compatibilité entre les observations historiques de Météo-France et les prévisions d'Open-Meteo, plusieurs contrôles de qualité sont appliqués lors de l'ingestion et de l'inférence.
    
    | Contrôle | Règle de validation | Étape |
    | --- | --- | --- |
    | Fuseau horaire | UTC | ETL |
    | Volume horaire | 168 lignes attendues, de J+1 à J+7 | ETL |
    | Volume journalier | 7 journées attendues | ETL |
    | Unicité temporelle | Absence de doublons | ETL |
    | Unités de mesure | °C, %, m/s, mm, hPa pour les variables du modèle | ETL |
    | Complétude | Couverture horaire de 100 % des variables du modèle pour la date cible | Inférence |
    | Valeurs aberrantes | Respect des bornes physiques définies | Inférence |
    | Fraîcheur | Prévisions récupérées depuis moins de 24 heures ou exactement 24 heures | Inférence |
    | Valeurs manquantes | Aucune imputation des variables du modèle | Inférence |
    | Date cible | J+1 en UTC | Inférence |

??? info "Gestion des erreurs et traçabilité"

    Les données brutes sont conservées dans S3 afin de garantir la traçabilité des données collectées.
    
    Chaque collecte météorologique est identifiée par un identifiant d'exécution (`forecast_run_id`) et une date de récupération (`retrieved_at`).
    
    Les rapports de qualité et les journaux d'exécution du pipeline sont également conservés dans S3.
    
    En cas de données météorologiques invalides, incomplètes ou obsolètes, la prédiction avec météo est refusée. Le modèle sans météo reste utilisable indépendamment de la disponibilité des prévisions.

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

    EVAL -->|Tunnel SSH| TRACK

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

??? info "Contrôles de qualité — Geod'air"
    Le pipeline applique plusieurs contrôles lors de l'ingestion, de la transformation et de la publication des observations de pollution atmosphérique.
    
    | Contrôle | Règle de validation | Étape |
    | --- | --- | --- |
    | Structure | Export non vide et présence des colonnes obligatoires | Ingestion |
    | Cohérence temporelle | Dates valides et comprises dans la période demandée | Ingestion |
    | Polluant | NO₂ uniquement pour le MVP | Ingestion |
    | Stations | Sélection de quatre stations parisiennes de référence | Transformation |
    | Validité | Indicateur de validité égal à 1 | Transformation |
    | Concentrations | Valeurs numériques, finies et positives ou nulles | Transformation |
    | Révisions | Priorité aux données issues des exports les plus récents | Transformation |
    | Doublons | Suppression des mesures identiques | Transformation |
    | Agrégation spatiale | Moyenne horaire des stations disponibles | Transformation |
    | Agrégation temporelle | Moyenne journalière des concentrations horaires disponibles | Transformation |
    | Couverture | Calcul du nombre et de la proportion d'heures valides | Transformation |
    | Continuité temporelle | Absence de jours manquants et de dates dupliquées | Publication |
    | Historique minimal | Au moins 30 jours | Publication |
    | Valeurs manquantes | Aucune interpolation ni imputation | Publication |
    | Journée en cours | Exclue du dataset publié | Publication |
    | Cohérence des versions | Interdiction de faire reculer la dernière observation | Publication |
    | Idempotence | Comparaison de l'empreinte SHA-256 du dataset | Publication |

??? info "Stations de référence — NO₂"

    Les quatre stations sélectionnées sont des stations de fond urbain exploitées par Airparif.

    | Code | Station | Localisation |  Latitude | Longitude |
    | --- | --- | --- | --- | --- |
    | FR04004 | Paris 18ème | Nord de Paris | 48.891666 | 2.346667 |
    | FR04014 | Paris 12ème | Est de Paris | 48.837223 | 2.393900 |
    | FR04037 | Paris 13ème | Sud-Est de Paris | 48.828610 | 2.360278 |
    | FR04060 | Paris 7ème | Ouest de Paris | 48.857200 | 2.293300 |

    Les concentrations horaires sont calculées à partir
    de la moyenne des mesures valides des stations disponibles.

    La concentration journalière est ensuite obtenue
    en calculant la moyenne des concentrations horaires.

    Le choix de stations de fond urbain permet de limiter
    l'influence directe des sources locales de pollution,
    notamment du trafic routier.


??? info "Gestion des révisions"
    L'ingestion incrémentale récupère une fenêtre de données commençant six jours avant la dernière observation publiée.
    Cette fenêtre est recalculée afin de prendre en compte les éventuelles corrections ou invalidations de mesures effectuées par le fournisseur.

??? info "Publication et traçabilité"
    Les données brutes, les mesures rejetées et les rapports de qualité sont conservés dans S3.
    
    Chaque nouvelle version valide du dataset est publiée
    dans un répertoire dédié. Le pointeur `latest.json`
    est mis à jour uniquement après la publication complète
    des fichiers.
    
    En cas d'échec de validation, la dernière version valide
    reste disponible pour l'application.
    
    La comparaison de l'empreinte SHA-256 permet d'éviter
    la publication d'une nouvelle version lorsque le dataset
    est inchangé.

??? warning "Limites"
    La couverture horaire est mesurée mais aucun seuil minimal de couverture n'est imposé pour les observations de NO₂.

    Les moyennes journalières peuvent donc être calculées à partir d'observations horaires partielles.
    De même, toutes les stations ne sont pas nécessairement disponibles à chaque heure.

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