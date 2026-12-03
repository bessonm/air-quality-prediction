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
    classDef source fill: #F1F5F9, stroke: #64748B, color: #334155
    classDef system fill: #DBEAFE, stroke: #2563EB, color: #1E3A8A, stroke-width: 2px
    classDef actor fill: #DCFCE7, stroke: #16A34A, color: #14532D
    class GEO, MF, OM source
    class SYSTEM system
    class USER, TEAM actor
```

## Cycle de vie

```mermaid
flowchart LR
    DATA["Data Engineering<br/>Automatique · Quotidien"]
    ML["Training & Deployment<br/>Manuel · Ponctuel"]
    RUN["Run & Inference<br/>À la demande"]
    DATA -->|Données actualisées| RUN
    ML -->|Modèles versionnés| RUN
    classDef data fill: #DBEAFE, stroke: #2563EB, color: #1E3A8A
    classDef ml fill: #EDE9FE, stroke: #7C3AED, color: #4C1D95
    classDef app fill: #DCFCE7, stroke: #16A34A, color: #14532D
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
    classDef source fill: #F1F5F9, stroke: #64748B, color: #334155
    classDef data fill: #DBEAFE, stroke: #2563EB, color: #1E3A8A
    class GEO, METEO, CRON source
    class ETL, RAW, CURATED, STAGING, LOGS data
```

??? info "Contrôles de qualité des données météorologiques"

    Afin d'harmoniser les variables, les unités et la granularité entre les observations historiques de Météo-France et les prévisions d'Open-Meteo, plusieurs contrôles de qualité sont appliqués lors de l'ingestion et de l'inférence.
    
    | Contrôle | Règle de validation | Étape |
    | --- | --- | --- |
    | Fuseau horaire | UTC | ETL |
    | Volume horaire | 168 lignes de prévisions horaires attendues, de J+1 à J+7 | ETL |
    | Volume journalier | 7 journées attendues | ETL |
    | Unicité temporelle | Absence de doublons | ETL |
    | Unités de mesure | °C, %, m/s, mm, hPa pour les variables du modèle | ETL |
    | Complétude | Couverture horaire de 100 % des variables du modèle pour la date cible | Inférence |
    | Valeurs aberrantes | Respect des plages de valeurs acceptées | Inférence |
    | Fraîcheur | Maximum 24 heures | Inférence |
    | Valeurs manquantes | Aucune imputation des variables du modèle | Inférence |
    | Date cible | J+1 en UTC | Inférence |

??? info "Bornes des variables météorologiques"
    | Variable | Minimum accepté | Maximum accepté |
    |---|---:|---:|
    | Température moyenne | -60 °C | 60 °C |
    | Humidité relative | 0 % | 100 % |
    | Vitesse moyenne du vent | 0 m/s | 100 m/s |
    | Cumul des précipitations | 0 mm | 1 000 mm |
    | Pression au niveau de la mer | 850 hPa | 1 100 hPa |

??? info "Gestion des erreurs et traçabilité"

    Les données brutes sont conservées dans S3 afin de garantir la traçabilité des données collectées.
    
    Chaque collecte météorologique est identifiée par un identifiant d'exécution (`forecast_run_id`) et une date de récupération (`retrieved_at`).
    
    Les rapports de qualité et les journaux d'exécution du pipeline sont également conservés dans S3.
    
    En cas de données météorologiques invalides, incomplètes ou obsolètes, la prédiction avec météo est refusée. Le modèle sans météo reste utilisable indépendamment de la disponibilité des prévisions.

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

    Chaque nouvelle version valide du dataset est publiée dans un répertoire dédié.
    Le pointeur `latest.json` est mis à jour uniquement après la publication complète des fichiers.

    En cas d'échec de validation, la dernière version valide reste disponible pour l'application.

    La comparaison de l'empreinte SHA-256 permet d'éviter la publication d'une nouvelle version lorsque le dataset est inchangé.

??? warning "Limites"
    La couverture horaire est mesurée mais aucun seuil minimal de couverture n'est imposé pour les observations de NO₂.

    Les moyennes journalières peuvent donc être calculées à partir d'observations horaires partielles.
    De même, toutes les stations ne sont pas nécessairement disponibles à chaque heure.


### Training & Deployment

```mermaid
flowchart LR
    DEV(["Équipe Data / ML"])

    subgraph LOCAL["Poste local"]
        DATA[("Dataset historique<br/>Geod'air et Météo-France")]
        TRAIN["Python / Prophet<br/>Entraînement, évaluation<br/>et publication MLflow"]
        MANIFEST["Manifeste<br/>models.json"]
        DATA --> TRAIN
        TRAIN --> MANIFEST
    end

    subgraph AWS["AWS — Paris"]
        subgraph EC2["EC2 — Docker Compose"]
            TRACK["MLflow Tracking<br/>Model Registry"]
            DB[("SQLite<br/>Volume persistant")]
            CONFIG["Manifeste des versions<br/>models.json"]
            BASE["MLflow Serving<br/>Prophet sans météo"]
            WEATHER["MLflow Serving<br/>Prophet avec météo"]
            TRACK <--> DB
            CONFIG -.-> BASE
            CONFIG -.-> WEATHER
            BASE -->|Résolution de version| TRACK
            WEATHER -->|Résolution de version| TRACK
        end

        S3[("Amazon S3<br/>Modèles et artefacts")]
        S3 -->|Chargement| BASE
        S3 -->|Chargement| WEATHER
    end

    DEV -.->|Lancement manuel| TRAIN
    TRAIN -->|HTTP via tunnel SSH| TRACK
    TRAIN -->|HTTPS via SDK AWS| S3
    MANIFEST -->|SCP| CONFIG
    DEV -.->|Déploiement manuel via SSH| BASE
    DEV -.->|Déploiement manuel via SSH| WEATHER
    classDef source fill: #F1F5F9, stroke: #64748B, color: #334155
    classDef data fill: #DBEAFE, stroke: #2563EB, color: #1E3A8A
    classDef ml fill: #EDE9FE, stroke: #7C3AED, color: #4C1D95
    class DEV source
    class DATA data
    class TRAIN, TRACK, DB, S3, MANIFEST, CONFIG, BASE, WEATHER ml
```

??? info
    Le manifeste `models.json` est transféré manuellement sur EC2.
    Il est utilisé par les deux services MLflow Serving ainsi que par FastAPI pour identifier les versions de modèles déployées et accéder à leurs métadonnées.

    Les modèles sont chargés au démarrage des services. Aucun réentraînement automatique n'est effectué.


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
    classDef data fill: #DBEAFE, stroke: #2563EB, color: #1E3A8A
    classDef ml fill: #EDE9FE, stroke: #7C3AED, color: #4C1D95
    classDef app fill: #DCFCE7, stroke: #16A34A, color: #14532D
    class NO2, METEO data
    class BASE, WEATHER ml
    class USER, UI, API app
```

??? info "Inférence"

    Les modèles Prophet sont figés après leur entraînement

    - Le modèle sans météo reçoit uniquement une date cible
    - Le modèle avec météo reçoit également les cinq variables météorologiques prévues pour cette date

    Les observations récentes de NO₂ sont utilisées pour la consultation de l'historique et la détermination de la date cible, mais ne modifient pas les paramètres des modèles.

    Par défaut, les deux modèles prédisent la concentration de NO₂ pour demain en UTC, afin de permettre leur comparaison.


## Choix d'architecture

| Composant                       | Choix technique              | Justification                                                          |
|---------------------------------|------------------------------|------------------------------------------------------------------------|
| Hébergement                     | AWS EC2 t3.small             | Infrastructure légère et élégible au free tiers                        |
| Calcul                          | CPU                          | Inférence Prophet peu coûteuse en ressources                           |
| Stockage objet                  | Amazon S3                    | Persistance des données et des artefacts indépendamment des conteneurs |
| Orchestration                   | Docker Compose               | Déploiement reproductible sur une instance unique                      |
| Planification                   | Cron                         | Traitement quotidien sans orchestrateur dédié                          |
| Entraînement                    | Poste local                  | Réduction des coûts et de la charge sur EC2                            |
| Expérimentations                | MLflow Tracking              | Traçabilité des paramètres et des performances                         |
| Versionnement des modèles       | MLflow Model Registry        | Identification des versions déployées                                  |
| Serving                         | MLflow Serving               | Mise à disposition indépendante des modèles                            |
| Stockage des métadonnées MLflow | SQLite sur volume persistant | Simplicité adaptée au MVP                                              |
| API                             | FastAPI                      | Découplage entre les modèles et l'interface                            |
| Interface                       | Streamlit                    | Visualisation interactive des résultats                                |

### Dimensionnement

| Ressource           | Configuration                  |
|---------------------|--------------------------------|
| Région AWS          | eu-west-3 — Paris              |
| Instance            | EC2 t3.small                   |
| Processeur          | 2 vCPU                         |
| Mémoire             | 2 Gio                          |
| GPU                 | Aucun                          |
| Services permanents | 5 conteneurs                   |
| ETL                 | Conteneur temporaire quotidien |
| Stockage            | 30Go EBS et Amazon S3          |
| Mise à l'échelle    | Verticale et manuelle          |

### Sécurité

- Accès administrateur à EC2 par SSH
- Accès administrateur à MLflow Tracking via un tunnel SSH
- FastAPI et MLflow Tracking non exposés directement à Internet
- Services MLflow Serving accessibles uniquement sur le réseau Docker
- Accès à S3 via un rôle IAM associé à EC2
- Secrets conservés dans un fichier `.env` non versionné, local à l'instance EC2 après git clone du projet

### Observabilité

Les mécanismes existants permettent de consulter :

- Les journaux d'exécution de l'ETL dans S3
- Les rapports de qualité des données
- Les statuts et durées des étapes du pipeline
- Les journaux des requêtes de prédiction
- La latence des prédictions réussies
- L'état de l'API via l'endpoint `/health`
- L'âge des dernières observations de NO₂
- Les versions des données et des modèles
- Les métriques d'évaluation enregistrées dans MLflow

### Compromis et Limites

L'architecture privilégie la simplicité, la maîtrise des coûts et l'éligibilité au free tiers AWS, et la
reproductibilité du déploiement.

L'entraînement est réalisé hors de l'infrastructure de production, tandis que les modèles préentraînés sont servis sur
une instance EC2.

Néanmoins, l'instance unique constitue un spof et l'application ne dispose ni de haute disponibilité ni de scaling
automatique.

Le MVP ne dispose pas d'un système centralisé d'alertes, d'un tableau de bord de supervision ni d'un suivi automatisé de
la qualité des prédictions en production.

Les métriques MLflow correspondent aux évaluations réalisées hors ligne et ne constituent pas une mesure de la
performance actuelle des modèles en production.
