# Vue physique du Walking Skeleton

Cette vue décrit le montage prévu par les scripts Boto3. Elle ne constitue pas
une preuve de déploiement. Le choix est une seule EC2 et le bucket S3 existant,
avec administration et accès web par Systems Manager.

```mermaid
flowchart TB
    Sources["API Geod'air et météo"]
    Poste["Poste autorisé<br/>AWS CLI et navigateur"]
    subgraph AWS["AWS"]
        SSM["Systems Manager<br/>Tunnel et commandes"]
        S3[("Bucket S3 privé existant")]
        subgraph VPC["VPC · sous-réseau public"]
            subgraph EC2["Une EC2 · Amazon Linux · Docker"]
                ETL["Conteneur ETL ponctuel<br/>run_pipeline.py"]
                Web["Conteneur Streamlit<br/>127.0.0.1:8501"]
                CSV["Quatre CSV embarqués"]
                CSV --> Web
            end
        end
    end
    Sources -->|HTTPS sortant| ETL
    ETL <-->|boto3 et rôle IAM| S3
    Poste <-->|Session IAM chiffrée| SSM
    SSM <-->|Tunnel vers le port local| Web
    SSM -->|Exécution manuelle| ETL
```

Aucun port entrant du Security Group n'est ouvert. L'IPv4 publique automatique
sert aux accès sortants vers SSM, GHCR, S3 et les API. Les deux images sont hébergées
sur GHCR ; aucun registre AWS n'est ajouté. Le port du dashboard n'est accessible
que sur la boucle locale de l'instance, via le tunnel SSM.

L'instance proposée est `t3.micro` avec 8 Gio EBS chiffrés, sous réserve de
vérification du compte et du volume traité. Pendant l'ETL, Streamlit est arrêté
pour réduire la pression mémoire, puis relancé. Les frais possibles, le rôle IAM,
les CIDR configurables et la procédure de destruction sont détaillés dans le
[guide de déploiement](../deployment.md). La destruction ne supprime pas S3.
