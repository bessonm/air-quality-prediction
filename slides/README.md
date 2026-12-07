# Demo Day — présentation Air Quality Prediction

14 diapositives principales (6 min 50 s, dont 55 s de démonstration) et une section d'annexes. Le fichier `index.md` reprend le thème `aifs` et comporte les références et des notes courtes. Copier dans `slides/` sur la branche souhaitée après revue ; aucune modification distante n'a été effectuée.

## Diagrammes as code

Les blocs `mermaid` de `slides/index.md` sont la source éditable. Les commandes npm
les convertissent en SVG avec `render_mermaid.py`, puis donnent à Marp la copie
`slides/index.rendered.md`. Ne pas modifier cette copie ni les fichiers `diagram-*` :
ils sont régénérés. Les notes orateur, références et séparateurs sont conservés.

Depuis la racine du dépôt (Node.js 22+ et Python 3, bibliothèque standard uniquement) :

```bash
PUPPETEER_SKIP_DOWNLOAD=true npm ci
npm run slides:browser     # installation initiale de Chrome épinglé
npm run slides:build       # dist/slides/index.html + assets
npm run slides:pdf         # dist/slides/presentation.pdf
npm run slides:dev         # http://localhost:8080/index.rendered.md
```

Le mode développement régénère les diagrammes quand `slides/index.md` ou
`slides/mermaid.json` change. `npm run slides:prepare` permet également de les
régénérer seuls, pour ouvrir `index.rendered.md` dans une prévisualisation Marp.

Mermaid CLI est épinglé dans `package.json` / `package-lock.json`, et Chrome dans
`slides/browser.mjs`. Le navigateur est installé sous `node_modules/.cache/slides-browser` ;
`BROWSER_PATH` permet d'utiliser un autre exécutable. Après installation, le rendu des
diagrammes ne télécharge aucun paquet. Les couleurs et la typographie des diagrammes
sont configurées dans `slides/mermaid.json`.

Si Ubuntu signale `No usable sandbox!`, utiliser uniquement pour ces sources locales
fiables `CHROME_NO_SANDBOX=1 npm run slides:pdf` (ou `slides:build` / `slides:dev`).
La CI utilise cette option sur son runner éphémère.

`npm run slides:publish` prépare les diagrammes une seule fois, exporte HTML et PDF,
puis copie le résultat dans `site/slides`. Cette commande ne publie rien à distance :
le workflow GitHub Pages existant réalise le déploiement sur la branche `main`.
Les PNG fournis sont copiés tels quels ; leur régénération est indépendante.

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
