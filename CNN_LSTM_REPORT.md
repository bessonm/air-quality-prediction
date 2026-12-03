# Air Quality Prediction — CNN-LSTM

## 1. Objectifs

Développer une approche Deep Learning pour prédire les concentrations journalières de NO₂ et de PM2.5 à Paris, comparer ses performances aux modèles statistiques et Machine Learning, étendre les prévisions à sept jours et quantifier leur incertitude.

## 2. Préparation des données

- Données Geod'air sur la période 2015–2026.
- Agrégation journalière des concentrations.
- Séparation temporelle des jeux d'entraînement, de validation et de test.
- Normalisation des concentrations.
- Construction de fenêtres temporelles glissantes.
- Évaluation finale à J+1 sur 692 observations par polluant.

Cette première approche est univariée et n'intègre pas encore les données météorologiques.

## 3. Architecture CNN-LSTM

L'architecture combine deux couches convolutives 1D, permettant d'extraire des motifs temporels locaux, et un réseau LSTM permettant de modéliser les dépendances temporelles.

Pipeline :

Historique → Conv1D → ReLU → Conv1D → ReLU → LSTM → Dropout → Linear → Prédiction.

L'entraînement est réalisé avec PyTorch et accéléré par CUDA lorsque disponible.

### Sélection des fenêtres temporelles

| Polluant | Fenêtres testées | Fenêtre retenue |
|---|---|---|
| NO₂ | 7, 14, 30, 60 jours | 30 jours |
| PM2.5 | 3, 7, 14, 30 jours | 3 jours |

## 4. Optimisation des hyperparamètres

L'optimisation est réalisée avec Optuna, à raison de 30 essais par polluant. MLflow assure le suivi des expériences, des paramètres et des métriques.

| Paramètre | NO₂ optimisé | PM2.5 optimisé |
|---|---:|---:|
| Meilleur essai | 7 | 11 |
| Canaux CNN | 16 / 32 | 16 / 16 |
| Kernel size | 5 | 3 |
| Hidden size | 128 | 32 |
| Couches LSTM | 2 | 2 |
| Dropout | 0.00278 | 0.36374 |
| Learning rate | 0.000737 | 0.002404 |
| Batch size | 16 | 16 |

### Résultats sur la validation

| Polluant | MSE référence | MSE optimisée | Gain |
|---|---:|---:|---:|
| NO₂ | 0.261130 | 0.256799 | 1.66 % |
| PM2.5 | 0.234556 | 0.224127 | 4.45 % |

L'analyse d'importance des hyperparamètres indique que le learning rate constitue un facteur important dans l'optimisation.

## 5. Benchmark final à J+1

| Polluant | Modèle | MAE | RMSE | R² |
|---|---|---:|---:|---:|
| NO₂ | Persistance | 5.705 | 7.704 | 0.269 |
| NO₂ | CNN-LSTM référence | 5.100 | 6.773 | 0.435 |
| NO₂ | CNN-LSTM optimisé | 5.130 | 6.818 | 0.428 |
| PM2.5 | Persistance | 3.133 | 4.680 | 0.437 |
| PM2.5 | CNN-LSTM référence | 3.103 | 4.433 | 0.495 |
| PM2.5 | CNN-LSTM optimisé | 3.027 | 4.329 | 0.518 |

Réduction de la MSE par rapport à la persistance :

- NO₂ référence : 22.70 %.
- PM2.5 optimisé : 14.43 %.

L'optimisation améliore les performances de validation des deux polluants, mais seuls les PM2.5 bénéficient d'une amélioration sur le test.

## 6. Comparaison avec Prophet et XGBoost

| Modèle | NO₂ MAE | NO₂ RMSE | PM2.5 MAE | PM2.5 RMSE |
|---|---:|---:|---:|---:|
| Persistance | 5.71 | 7.70 | 3.13 | 4.68 |
| Prophet | 6.25 | 8.34 | 4.68 | 6.76 |
| XGBoost | 5.19 | 6.86 | 3.08 | 4.43 |
| Prophet + XGBoost | 4.86 | 6.57 | 3.06 | 4.45 |
| CNN-LSTM référence | 5.10 | 6.77 | 3.10 | 4.43 |
| CNN-LSTM optimisé | 5.13 | 6.82 | 3.03 | 4.33 |

Source : notebook 003-prophet_xgboost_no2_pm25.ipynb.

L'hybride Prophet + XGBoost obtient les meilleures performances sur le NO₂, tandis que le CNN-LSTM optimisé obtient les meilleures performances sur les PM2.5.

Les protocoles d'entraînement diffèrent légèrement. La comparaison reste indicative.

## 7. Prévisions multi-horizons

Les modèles existants sont réutilisés sans nouvel entraînement pour générer des prévisions récursives de J+1 à J+7.

Chaque concentration prédite est réinjectée dans la fenêtre temporelle pour calculer la prévision suivante.

Modèles retenus pour le démonstrateur :

- NO₂ : CNN-LSTM référence, fenêtre de 30 jours.
- PM2.5 : CNN-LSTM optimisé, fenêtre de 3 jours.

### Résultats approximatifs à J+7

| Indicateur | NO₂ | PM2.5 |
|---|---:|---:|
| RMSE CNN-LSTM | 8.3 | 6.5 |
| RMSE persistance | 10.8 | 8.5 |
| Réduction de MSE | 41 % | 43 % |

Le CNN-LSTM dépasse la persistance sur les sept horizons étudiés.

Le R² reste positif jusqu'à J+7 pour le NO₂, mais devient légèrement négatif à partir de J+5 pour les PM2.5.

Les valeurs exactes sont disponibles dans les fichiers CSV exportés.

## 8. Estimation de l'incertitude

Des intervalles de prédiction à 80 % et 95 % sont construits à partir des quantiles empiriques des résidus de validation, indépendamment pour chaque horizon.

La couverture est ensuite évaluée sur le jeu de test.

| Polluant | Couverture nominale | Couverture observée approximative |
|---|---:|---:|
| NO₂ | 80 % | 73–78 % |
| NO₂ | 95 % | 89–94 % |
| PM2.5 | 80 % | 74–77 % |
| PM2.5 | 95 % | 91–93 % |

Les intervalles présentent une légère sous-calibration. Leur couverture historique ne garantit pas la couverture des futures observations.

## 9. Application Streamlit

L'application permet de visualiser les résultats expérimentaux à travers cinq onglets :

1. Prévisions interactives de J+1 à J+7.
2. Comparaison des modèles à J+1.
3. Performances multi-horizons.
4. Intervalles de prédiction et couverture observée.
5. Architecture et optimisation des hyperparamètres.

### Lancement

Depuis la racine du dépôt :

    python -m pip install streamlit plotly
    python -m streamlit run dashboard/app.py

Adresse locale : http://localhost:8501

### Fichiers nécessaires

    dashboard/app.py
    artifacts/cnn_lstm/forecast/
        benchmark_multihorizon.csv
        prediction_coverage.csv
        prediction_intervals.json
        NO2_forecast.csv
        PM25_forecast.csv

Les fichiers sont générés par le notebook 009.

L'application utilise actuellement des prévisions précalculées à partir des dernières observations historiques disponibles. Elle ne réalise pas encore de prévisions actualisées automatiquement.

## 10. Stack technique

- Python
- Pandas / NumPy
- Scikit-learn
- PyTorch / CUDA
- Optuna
- MLflow
- Matplotlib
- Streamlit
- Plotly
- Git / GitHub

## 11. Limites et perspectives

- Absence de variables météorologiques.
- Propagation des erreurs lors des prévisions récursives.
- Difficulté à anticiper les pics de pollution.
- Convergence progressive des prévisions vers des valeurs stables.
- Vérification nécessaire de la continuité journalière des fenêtres de backtesting.
- Sélection des variantes finales à partir des résultats du test, nécessitant une future évaluation indépendante.
- Intervalles empiriques calibrés sur une validation également utilisée pour l'optimisation.

Perspectives :

- Intégration des données météorologiques.
- Architecture multivariée.
- Entraînement direct multi-horizons.
- Amélioration de la calibration des intervalles.
- Automatisation de l'ingestion des données.
- Déploiement cloud et monitoring.

## 12. Conclusion

Le CNN-LSTM constitue une approche complémentaire aux modèles statistiques et Machine Learning. Les résultats démontrent une amélioration par rapport à la persistance jusqu'à sept jours sur les données évaluées.

L'application Streamlit centralise les résultats expérimentaux et permet de visualiser les prévisions, leurs performances et leur incertitude.