# Vue logique du Walking Skeleton

Le périmètre de cette livraison comporte deux fonctions indépendantes : produire
des datasets validés et consulter les résultats de modélisation déjà disponibles.
Leur raccordement à un modèle servi en ligne est hors de ce premier skeleton.

```mermaid
flowchart TB
    Sources["Geod'air et météo"] --> Collecte["Collecter les données"]
    Collecte --> Brutes[("Données brutes")]
    Brutes --> Preparation["Nettoyer, joindre et valider"]
    Preparation --> Validees[("Datasets et rapports qualité")]
    Resultats[("Prévisions existantes")]
    Resultats --> Consultation["Consulter les prévisions"]
    Consultation --> Utilisateur["Utilisateur autorisé"]
```

Le pipeline est déclenché manuellement et s'arrête après exécution. La consultation
ne déclenche ni collecte ni entraînement. Le stockage des données survit à la
suppression du calcul. Voir la [vue physique](physic.md) et les
[procédures reproductibles](../deployment.md).
