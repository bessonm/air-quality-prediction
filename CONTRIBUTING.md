# Documentation

La documentation du projet utilise [Zensical](https://zensical.org/).

La documentation est accessible à l'adresse : [bessonm.github.io/air-quality-prediction](https://bessonm.github.io/air-quality-prediction/).

Pour voir des exemples de syntaxes en markdown et Zensical:
- [toolbox](docs/toolbox.md)
- preview [http://localhost:8000/toolbox/](http://localhost:8000/toolbox/)

## Pour lancer la documentation en local
- Installer les dépendances :
```bash
uv sync --locked --group dev
 ```

- Puis démarrer en local :
```bash
uv run --locked zensical serve
```

### Pour générer le site statique dans dossier `site/`
```bash
uv run --locked zensical build --strict
```