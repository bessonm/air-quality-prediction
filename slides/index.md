---
style: |
  section.cnn {
    padding: 45px 55px;
    justify-content: center;
    align-items: center;
    text-align: center;
    font-size: 23px;
  }

  section.cnn h1 {
    width: 100%;
    font-size: 36px;
    margin: 0 0 25px;
    text-align: center;
    color: #10243a;
  }

  section.cnn p {
    width: 100%;
    margin: 10px 0;
    text-align: center;
  }

  section.cnn p:has(img) {
    display: flex;
    justify-content: center;
    align-items: center;
    gap: 20px;
  }

  section.cnn img {
    object-fit: contain;
    max-width: 100%;
  }

  section.cnn table {
    margin: 15px auto;
    font-size: 22px;
    width: 85%;
    table-layout: auto;
  }

  section.cnn td,
  section.cnn th {
    padding: 10px 15px;
    text-align: center;
    white-space: normal;
    overflow-wrap: break-word;
  }

  section.cnn th {
    background: #10243a;
    color: white;
  }

  section.cnn strong {
    color: #0e7490;
  }

  section.cnn pre {
    width: 95%;
    box-sizing: border-box;
    margin: 20px auto;
    font-size: 21px;
    padding: 20px;
    background: #edf6f7;
  }

  section.cnn blockquote {
    width: 90%;
    box-sizing: border-box;
    margin: 15px auto;
    padding: 10px 15px;
    font-size: 21px;
    background: #edf6f7;
    border-left: 4px solid #0e7490;
  }

  section.cnn em {
    font-size: 17px;
    color: #475569;
  }

    section.cnn p:has(img) {
    display: flex !important;
    flex-direction: row !important;
    justify-content: center !important;
    align-items: center !important;
    gap: 30px;
  }

  section.cnn p:has(img) img {
    flex-shrink: 0;
    object-fit: contain;
  }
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


---
---

<!-- _class: cnn -->
<!-- _header: "AIFS / Analyse du signal" -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

---

<!-- _class: cnn -->
<!-- _header: "AIFS / Analyse exploratoire" -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# Analyse temporelle et fréquentielle

![w:530 h:340](assets/fft.png) ![w:530 h:340](assets/autocorrelation.png)

**Périodicités et dépendances temporelles**

Composante hebdomadaire du NO₂ · Saisonnalité annuelle

> Exploiter l'historique pour anticiper les concentrations.

---

<!-- _class: cnn -->
<!-- _header: "AIFS / Modélisation" -->
<!-- _footer: "Air Quality Prediction · Deep Learning" -->

# Architecture CNN-LSTM

```text
  Historique  ──→  CNN 1D  ──→  LSTM  ──→  Prédiction
   pollution       Filtrage     Mémoire        J+1
```

### CNN — Extraction des caractéristiques

Identification des motifs locaux du signal.

### LSTM — Apprentissage temporel

Exploitation des dépendances dans le temps.

**Une architecture adaptée aux séries temporelles.**

---

<!-- _class: cnn -->
<!-- _header: "AIFS / Analyse multivariée" -->
<!-- _footer: "Air Quality Prediction" -->

# Intégration de la météo

![w:650 h:420](assets/weather-correlations.png) ![w:400 h:420](assets/cnn-weather.png)

**Dispersion · Transport · Lessivage atmosphérique**

---

<!-- _class: cnn -->
<!-- _header: "AIFS / Évaluation" -->
<!-- _footer: "Air Quality Prediction · Expérimentations" -->

# Optimisation et performances

**Optuna — 30 essais par polluant**

| Modèle | MAE | RMSE |
| :--- | :---: | :---: |
| Persistance | 5,83 | 7,98 |
| Prophet | 6,36 | 8,39 |
| CNN-LSTM | 5,35 | 7,14 |
| Prophet + météo | 4,45 | 5,82 |
| **CNN-LSTM + météo** | **4,27** | **5,54** |

*NO₂ — Prédiction J+1 — Erreurs en µg/m³*

**−20,3 % avec météo · −4,1 % par rapport à Prophet + météo**

## −20,3 % pour le NO₂

Réduction de l'erreur grâce à la météo.

*Optimisation univariée et benchmark final distincts.*
*Météo observée lors de l'évaluation.*