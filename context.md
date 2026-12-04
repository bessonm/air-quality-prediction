# Demo Day — présentation Air Quality Prediction

14 diapositives principales (6 min 50 s, dont 55 s de démonstration) et une section d'annexes. Le fichier `index.md` reprend le thème `aifs` et comporte les références et des notes courtes. Copier dans `slides/` sur la branche souhaitée après revue ; aucune modification distante n'a été effectuée.

## Diagrammes as code

Les blocs `mermaid` sont conservés directement dans `index.md`. Ils constituent la source éditable. Le rendu de ces blocs dépend de l'intégration Mermaid à Marp ; si l'outil ne les interprète pas, il affichera du code. Pour un rendu portable, utiliser le script facultatif `render_mermaid.py` qui extrait chaque bloc, appelle Mermaid CLI et crée un `index.rendered.md` référençant les SVG générés. Les sources Mermaid restent intactes dans `index.md`. Aucun téléchargement n'est nécessaire pour lire le Markdown ; l'exécution de `npx` nécessite Node.js et peut nécessiter un accès réseau. En environnement CI, épingler une version validée de Mermaid CLI et de Chromium.

```bash
# Depuis ce dossier, avec Node.js et Python installés :
python render_mermaid.py
npx @marp-team/marp-cli index.rendered.md --theme themes/aifs.css --html -o index.html
# PDF (nécessite un navigateur compatible) :
npx @marp-team/marp-cli index.rendered.md --theme themes/aifs.css --html --pdf -o index.pdf
```

Ces commandes sont des propositions d'intégration, non testées ici. Vérifier la lisibilité et les exports avant le Demo Day. Si le thème existant du dépôt est préféré, conserver `slides/themes/aifs.css` et vérifier la mise en page.

## Graphique quantitatif et carte

Le PNG MAE est généré avec Matplotlib à partir des valeurs exactes du manifeste de la branche `test`. La carte réutilise les contours administratifs simplifiés de la version précédente (source Ville de Paris, ODbL) et les positions de stations documentées dans l'architecture physique. Le script recadre cette carte pour la slide. La carte n'est pas produite par Mermaid, qui ne constitue pas un moteur cartographique. Les images générées sont déjà incluses ; pour les reproduire :

```bash
python -m pip install matplotlib cairosvg
python render_charts.py
```

## Sources et vérifications

- Branche `test`, commit consulté `061af5d3133042afde6f70ec4294058f002429fa` ; scores et protocole : `artifacts/prophet_mlflow_aws/models.json`.
- Corrélations : notebook 010 (maximum absolu de Spearman sur les retards 0–30, Pearson au même retard). Les matrices originales complètes de la branche peuvent être ajoutées en annexe si souhaité (`assets/weather-correlations.png`).
- Disponibilité des stations : notebook 001. Volumes bruts, non taux de validité.
- ETL, architecture et observabilité : documentation Zensical / `docs/arch/physic.md`.
- L'adresse de démonstration reprend celle de la branche ; vérifier sa disponibilité avant la présentation.
- La démonstration ne valide pas le gain opérationnel. L'évaluation du manifeste utilise la météo observée, non les prévisions. Le manifeste indique `git_dirty=true`.
- L'attribution Open-Meteo doit être correctement appliquée à l'application et aux données dérivées, avec indication des modifications si nécessaire. Licence : https://open-meteo.com/en/license.
