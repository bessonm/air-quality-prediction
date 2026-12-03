---
marp: true
theme: aifs
size: 16:9
paginate: true
header: "AIFS / Présentation toolbox"
footer: "Air Quality Prediction · Démonstration uniquement"
title: "Presentation Toolbox — AIFS"
description: "Démonstration des possibilités de Markdown, Marp et CSS."
author: "Projet AIFS"
lang: fr
math: mathjax
---

<!-- _class: cover -->
<!-- _paginate: false -->
<!-- _header: "" -->

**PROJET AIFS / 01**

# Presentation Toolbox
## Markdown + Marp + CSS

Une base pour raconter, illustrer et présenter.

<!-- Présenter cette toolbox comme une démonstration technique. Les données sont fictives et ne constituent aucun résultat scientifique. -->

---

# Une hiérarchie lisible
## Un sous-titre pour guider le regard

Du **gras** pour insister, de l’*italique* pour nuancer,
du `code` pour nommer une variable.

> Une diapositive porte une idée ; le discours apporte le détail.

### Pour aller plus loin
[Découvrir Marp](https://marp.app/) · Accents : qualité, prévision, météo.

---

# Structurer, puis révéler

- Une idée principale
  - Un détail pour préciser le propos

1. Poser une question
2. Construire une réponse

**À révéler avec → :**

* Observer
* Comparer
* Expliquer

<!-- Les puces avec une étoile sont des fragments dans le lecteur HTML Bespoke. Les listes avec un tiret restent visibles. -->

---

# Du code, sans exécution

```python
import numpy as np

def concentration_moyenne(valeurs):
    # Jeu de données fictif ; ignorer les valeurs absentes.
    mesures = np.asarray(valeurs, dtype=float)
    return np.nanmean(mesures)

exemple = concentration_moyenne([12.0, 18.0, np.nan])
```

La coloration Python est intégrée à Marp.
Ce fragment illustre la mise en forme, pas une analyse.

---

# Des tableaux à taille humaine

| Polluant | Unité | Valeur fictive | Statut du jeu |
| :--- | :--- | ---: | :--- |
| NO₂ | µg/m³ | 18 | Exemple A |
| PM₂.₅ | µg/m³ | 9 | Exemple B |
| O₃ | µg/m³ | 42 | Exemple C |

**Données entièrement fictives.**
Les statuts sont des étiquettes de démonstration.

---

<!-- _backgroundColor: "#edf6f7" -->

![bg right:42% 85%](assets/city.svg)

# L’image fait respirer

Un SVG local, un fond doux,
une composition en deux parties.

`bg right:42% 85%`

Le panneau occupe 42 % de la largeur ;
l’image est dimensionnée à 85 %.

---

# Écrire les mathématiques

Pour une observation $y_i$ et une prédiction $\hat{y}_i$,
l’erreur absolue est $|y_i - \hat{y}_i|$.

$$
\mathrm{MAE} = \frac{1}{n}\sum_{i=1}^{n}|y_i - \hat{y}_i|
$$

Formule illustrative : aucun score de modèle n’est présenté.
MathJax est fourni par Marp et produit ici des SVG intégrés.

---

<!-- _class: section -->

# Une identité, plusieurs ambiances

**Navy / Slate / White / Cyan**

| Couleur | Valeur | Usage |
| :--- | :--- | :--- |
| Navy | `#10243a` | Fond de section |
| Slate | `#475569` | Texte secondaire sur fond clair |
| White | `#f8fafc` | Surface claire |
| Cyan | `#67e8f9` | Accent sur fond sombre |

Police système · Espaces généreux · Classe locale `section`

---

# Du texte à la structure visuelle

![w:1080 Diagramme : Données → Traitement → Modèle → Prédiction](assets/pipeline.svg)

Un pipeline conceptuel en **SVG local**, dimensionné avec `w:1080`.

Le fichier se modifie indépendamment du Markdown.
Aucun moteur de diagrammes supplémentaire.

---

<!-- _class: features -->
<!-- _backgroundColor: "#edf6f7" -->
<!-- _header: "AIFS / Le lecteur de présentation" -->

# Prêt à présenter

- **← / →** : naviguer entre les diapositives et les fragments.
- **F** : plein écran · **O** : vue d’ensemble.
- **P** : ouvrir la vue présentateur et les notes.
- En-tête, pied de page et pagination : directives Marp.
- Fond et classe de cette page : directives locales `_…`.

**À vous d’écrire la suite dans `slides/index.md`.**

<!-- Exemple de note orateur : montrer la pagination, puis ouvrir la vue présentateur avec P. Les notes font partie du HTML publié ; ne pas y placer d’informations confidentielles. -->
