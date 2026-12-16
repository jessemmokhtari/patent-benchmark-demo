# Maquette du tableau de bord (4 pages)

Plan de construction pour Power BI Desktop (étape 7, à faire à la main). Tous les champs et mesures existent déjà
dans le modèle (`power_query_steps.md`, `dax_measures.md`). Valeurs « à retrouver » : calculées en SQL sur la base chargée.

**Titre commun (toutes les pages)** : « Démo – benchmark de brevets (données publiques USPTO) ». Pas de logo, pas de charte NXP.

**Note de bas de page (toutes les pages, zone de texte)** :
« Données publiques USPTO – échantillon de démonstration. Brevets américains *utility* accordés 2015–2024. Chiffres valables dans cet échantillon uniquement. »

**Toute donnée simulée est étiquetée « SIMULÉ »** : titre du visuel, nom de la mesure, bandeau de page.

## Réglages communs

- **Canevas** 16:9 (1280 × 720). Un thème, une police, des tailles de texte identiques sur les 4 pages.
- **Une couleur fixe par entreprise** (Format → Couleurs des données, ou un thème JSON), identique partout. Proposition, lisible en cas de daltonisme et sans reprendre de charte d'entreprise :
  Texas Instruments `#0072B2` · Infineon `#E69F00` · STMicroelectronics `#009E73` · NXP `#CC79A7`.
- **Segments synchronisés** (Affichage → Synchroniser les segments) sur les pages 1 à 3 : `dim_assignee[entreprise]` (liste) et `dim_date[annee]` (plage).
  Page 4 : les mêmes segments, plus la catégorie simulée.
- **Titres de visuels explicites**, avec l'unité : « Nombre de brevets accordés », « Citations reçues par brevet (moyenne) ».
- **Texte alternatif** sur chaque visuel (accessibilité) et ordre de tabulation logique.
- Toujours `dim_assignee[entreprise]` comme axe ou légende, jamais `fact_patent[entreprise]` (voir `dax_measures.md`).

---

## Page 1 – Vue d'ensemble

Objectif : en 10 secondes, qui dépose le plus et de quoi on parle.

```
+--------------------------------------------------------------+
| Démo – benchmark de brevets (données publiques USPTO)        |
| [Segment Année ───────]  [Segment Entreprise: 4 cases]       |
| [KPI Nb brevets] [KPI Citations moy.] [KPI Domaines CPC] [KPI Cités ≥1 %] |
| [Barres : brevets par entreprise    ]  [Colonnes : brevets par année, empilées par entreprise] |
| Note de bas de page                                          |
+--------------------------------------------------------------+
```

| Visuel | Type | Champs | Titre |
|---|---|---|---|
| 4 cartes KPI | Carte | `[Nb brevets]` · `[Citations moyennes par brevet]` · `[Nb domaines CPC couverts]` · `[Part des brevets cités au moins une fois %]` | « Brevets accordés », « Citations reçues par brevet », « Domaines CPC couverts », « Brevets cités au moins une fois » |
| Dépôts par entreprise | Barres horizontales triées | Axe : `dim_assignee[entreprise]` · Valeur : `[Nb brevets]` · étiquettes de données | « Brevets accordés par entreprise » |
| Évolution par année | Colonnes empilées | Axe : `dim_date[annee]` · Légende : `dim_assignee[entreprise]` · Valeur : `[Nb brevets]` | « Brevets accordés par année » |
| Segments | Segment | `dim_date[annee]` (plage), `dim_assignee[entreprise]` | – |

**À retrouver, sans filtre** : 28 965 brevets ; Texas Instruments 9 331 · Infineon 7 555 · STMicroelectronics 6 917 · NXP 5 162 ;
citations moyennes 1,40 ; 318 domaines CPC ; 38,59 % de brevets cités au moins une fois.

---

## Page 2 – Technologies

Objectif : où chaque entreprise dépose (domaines CPC), sans double comptage.

```
+--------------------------------------------------------------+
| Titre + segments (Année, Entreprise)                         |
| [Barres empilées : brevets par section CPC et entreprise ]   |
| [Matrice : sous-classe CPC (top 15) × entreprise ] [KPI domaines CPC] |
| Note de bas de page                                          |
+--------------------------------------------------------------+
```

| Visuel | Type | Champs | Titre |
|---|---|---|---|
| Sections CPC | Barres empilées 100 % ou empilées | Axe : `dim_cpc[cpc_section_libelle]` · Légende : `dim_assignee[entreprise]` · Valeur : `[Nb brevets]` | « Brevets par grand domaine technologique (CPC) » |
| Détail par sous-classe | Matrice | Lignes : `dim_cpc[cpc_subclass]` · Colonnes : `dim_assignee[entreprise]` · Valeurs : `[Nb brevets]` · filtre visuel **Top 15** sur `[Nb brevets]` | « 15 sous-classes CPC les plus déposées (ex. H01L) » |
| Largeur technologique | Carte (ou barres par entreprise) | `[Nb domaines CPC couverts]` | « Sous-classes CPC distinctes couvertes » |

**À savoir et à écrire dans une zone de texte** : « Un brevet compte une fois dans chacune de ses sous-classes CPC : la somme des lignes dépasse le nombre de brevets. »
Cela évite la question « pourquoi le total ne tombe pas juste ».

**À retrouver** : 318 sous-classes CPC au total ; 179 pour NXP seul (sans filtre d'année).

---

## Page 3 – Évolution

Objectif : tendances par année et par entreprise, avec les deux réserves de lecture bien visibles.

```
+--------------------------------------------------------------+
| Titre + segments (Entreprise)                                |
| [Courbes : brevets par année et par entreprise  ]            |
| [Courbes : citations moyennes par année ]  [Tableau : évolution % ] |
| [Zone de texte : « Lire avec prudence » (2 réserves)]        |
| Note de bas de page                                          |
+--------------------------------------------------------------+
```

| Visuel | Type | Champs | Titre |
|---|---|---|---|
| Tendance | Courbes | Axe : `dim_date[annee]` · Légende : `dim_assignee[entreprise]` · Valeur : `[Nb brevets]` | « Brevets accordés par année et par entreprise » |
| Impact moyen | Courbes ou colonnes | Axe : `dim_date[annee]` · Légende : `dim_assignee[entreprise]` · Valeur : `[Citations moyennes par brevet]` | « Citations reçues par brevet (moyenne), selon l'année d'octroi » |
| Évolution annuelle | Tableau ou matrice | Lignes : `dim_date[annee]` · Colonnes : `dim_assignee[entreprise]` · Valeurs : `[Évolution sur un an %]` | « Variation du nombre de brevets sur un an » |

**Zone de texte « Lire avec prudence » (obligatoire sur cette page)** :
1. « Citations : un brevet récent a eu moins de temps pour être cité ; les années récentes sont mécaniquement sous-évaluées. »
2. « NXP : la série est discontinue avant 2017 dans ces données (ex-Freescale rattaché à partir de 2016). Le saut 2016 → 2017 n'est pas une croissance du portefeuille. »

**À retrouver (brevets par année : Infineon / NXP / STMicroelectronics / Texas Instruments)** :
2015 : 774 / 285 / 786 / 823 · 2016 : 923 / 301 / 808 / 911 · 2017 : 1 028 / 895 / 740 / 941 · 2018 : 870 / 696 / 711 / 790 · 2019 : 849 / 646 / 741 / 894 ·
2020 : 749 / 649 / 638 / 1 148 · 2021 : 597 / 479 / 597 / 970 · 2022 : 583 / 469 / 582 / 910 · 2023 : 623 / 426 / 673 / 977 · 2024 : 559 / 316 / 641 / 967.
Citations moyennes en 2024 : 0,07 (toutes entreprises). `Évolution sur un an %` 2024 : −8,00 % (toutes) ; −25,82 % (NXP).

---

## Page 4 – Évaluation interne (SIMULÉE) × indicateurs externes

Objectif : montrer le croisement de deux sources et un exemple d'aide à la décision.

```
+--------------------------------------------------------------+
| ██ BANDEAU : « Score d'évaluation simulé pour la démonstration – données SIMULÉES » ██ |
| Titre + segments (Année, Entreprise, Catégorie simulée)      |
| [KPI taux évalués] [KPI score moyen] [KPI stratégiques] [KPI à abandonner très cités] |
| [Nuage : score simulé vs citations reçues] [Barres : répartition par catégorie simulée] |
| [Tableau : brevets « à abandonner » très cités (aide à la décision)] |
| Note de bas de page                                          |
+--------------------------------------------------------------+
```

Le bandeau est une forme pleine largeur, couleur d'alerte distincte des couleurs d'entreprise, texte lisible, placé tout en haut.
**Chaque titre de visuel de cette page contient « (SIMULÉ) »**.

| Visuel | Type | Champs | Titre |
|---|---|---|---|
| Qualité du croisement | Carte | `[Taux de brevets évalués % (SIMULÉ)]` | « Brevets publics ayant une évaluation (SIMULÉ) » |
| Score moyen | Carte | `[Score d'évaluation moyen (SIMULÉ)]` | « Score d'évaluation moyen (SIMULÉ) » |
| Stratégiques | Carte | `[Nb brevets « stratégiques » (SIMULÉ)]` | « Brevets « stratégiques » (SIMULÉ) » |
| Aide à la décision | Carte | `[Nb brevets « à abandonner » très cités (SIMULÉ)]` | « « À abandonner » mais très cités (SIMULÉ) » |
| Nuage de points | Nuage | Détails : `fact_patent[patent_id]` · X : `fact_patent[nb_citations_recues]` (moyenne) · Y : `dim_evaluation_simulee[score_evaluation_simule]` (moyenne) · Légende : `dim_assignee[entreprise]` · transparence 70 % | « Score simulé vs citations reçues, par brevet (SIMULÉ) » |
| Impact par score | Colonnes | Axe : `dim_evaluation_simulee[score_evaluation_simule]` · Valeur : `[Citations moyennes par brevet]` | « Citations moyennes selon le score simulé (SIMULÉ) » |
| Catégories | Barres | Axe : `dim_evaluation_simulee[categorie_simulee]` · Valeur : `[Nb brevets]` · filtre visuel : catégorie non vide | « Répartition par catégorie simulée (SIMULÉ) » |
| Brevets à décider | Tableau | `fact_patent[patent_id]`, `fact_patent[patent_title]`, `dim_assignee[entreprise]`, `fact_patent[nb_citations_recues]`, `dim_evaluation_simulee[score_evaluation_simule]`, `dim_evaluation_simulee[date_revue_simulee]` · filtres visuel : `categorie_simulee` = « à abandonner » et `nb_citations_recues` ≥ 5 · tri décroissant sur les citations | « Brevets « à abandonner » mais très cités (SIMULÉ) – exemple d'aide à la décision » |

Points d'attention :
- **Le score simulé est un entier de 1 à 5** : le nuage de points empile les points sur 5 colonnes. Le graphique « Citations moyennes selon le score simulé » rend le lien lisible ; garder les deux.
- **Les brevets sans évaluation** (40 % du total) apparaissent comme « (Vide) » : filtrer le visuel des catégories, et laisser la carte « Brevets publics ayant une évaluation » en parler.
- **Phrase à dire** : « Le score est généré avec une graine fixe, volontairement un peu lié aux citations : il illustre la méthode de croisement, pas une évaluation réelle. »

**À retrouver, sans filtre** : taux évalués 59,68 % ; score moyen 2,98 ; 5 422 stratégiques ; 33 brevets « à abandonner » très cités (dont 9 NXP).

---

## Contrôles avant d'exporter en PDF (étape 9)

- Les 4 pages affichent le titre commun et la note de bas de page ; la page 4 affiche aussi le bandeau SIMULÉ.
- Chaque carte retrouve la valeur « à retrouver » de sa page (sinon : se reporter au §4 de `dax_measures.md`).
- Aucun logo, aucun nom de produit, aucune couleur NXP.
- Aucun chiffre présenté comme « vérité sur NXP » : toujours « dans cet échantillon public ».
