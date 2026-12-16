# Démo – benchmark de brevets (données publiques USPTO)

Mini-démo d'une chaîne complète de valorisation de données brevets : **fichiers publics → SQL Server → Power BI**,
avec harmonisation des noms, contrôle qualité, croisement avec une évaluation **SIMULÉE**, et mini-migration Tableau → Power BI.

> **Données publiques USPTO uniquement. Aucune donnée interne d'aucune entreprise.**
> Tout chiffre vaut « dans cet échantillon public ». Toute donnée simulée est étiquetée « SIMULÉ ».
> Aucun logo ni charte d'entreprise n'est utilisé.

## Objectif

Comparer le portefeuille de brevets américains de quatre fabricants de semi-conducteurs
(NXP, Infineon, STMicroelectronics, Texas Instruments), sur dix ans, avec des indicateurs d'activité (volume), d'impact (citations)
et de largeur technologique (domaines CPC), puis montrer comment une évaluation interne se croiserait avec ces indicateurs externes.

## Chaîne de traitement

```
PatentsView (Zenodo, 31/12/2024)           évaluation interne SIMULÉE (Python, graine fixe)
        │ 01_download.py                                   │ 04_simulate_internal_eval.py
        ▼                                                  │
  data/raw/*.tsv.zip                                       │
        │ 02a / 02b / 02_filter_clean.py (+ table de noms) │
        ▼                                                  ▼
  data/processed/*.csv ───────────────► 03_load_sqlserver.py (BULK INSERT)
                                                           │
                                  SQL Server : dbo (public) · interne (SIMULÉ) · bi (vues en étoile)
                                                           │
                                   Power BI (4 pages)  ·  Tableau Public (mini-migration)
```

## Résultats clés (échantillon public, brevets `utility` accordés 2015–2024)

| Entreprise | Brevets |
|---|---|
| Texas Instruments | 9 331 |
| Infineon | 7 555 |
| STMicroelectronics | 6 917 |
| NXP | 5 162 |
| **Total** | **28 965** |

Croisement avec l'évaluation SIMULÉE : 98,04 % des identifiants évalués retrouvés dans les données publiques ; 59,68 % des brevets publics évalués.
Détail : [docs/data_quality_report.md](docs/data_quality_report.md).

## Étapes et fichiers

| Étape | Fichier | Rôle |
|---|---|---|
| 1 | [scripts/01_download.py](scripts/01_download.py), [docs/columns_used.md](docs/columns_used.md) | téléchargement (taille et MD5 contrôlés) et colonnes retenues |
| 2 | `scripts/02a_explore_assignee_names.py`, `02b_build_name_mapping.py`, `02_filter_clean.py` | filtrage, nettoyage, [table de correspondance des noms](data/reference/assignee_name_mapping.csv) |
| 3 | [sql/01_create_tables.sql](sql/01_create_tables.sql), [sql/02_views_star_schema.sql](sql/02_views_star_schema.sql), [scripts/03_load_sqlserver.py](scripts/03_load_sqlserver.py) | tables, vues en étoile, chargement `BULK INSERT` |
| 3 bis | [scripts/04_simulate_internal_eval.py](scripts/04_simulate_internal_eval.py) | évaluation interne **SIMULÉE** |
| 4 | [sql/03_quality_checks.sql](sql/03_quality_checks.sql), [docs/data_quality_report.md](docs/data_quality_report.md) | contrôles qualité |
| 5 | [powerbi/power_query_steps.md](powerbi/power_query_steps.md) | connexion, Power Query, modèle |
| 6 | [powerbi/dax_measures.md](powerbi/dax_measures.md), [sql/04_dax_verification.sql](sql/04_dax_verification.sql) | mesures DAX et leurs chiffres de référence SQL |
| 7 | [powerbi/dashboard_blueprint.md](powerbi/dashboard_blueprint.md) | maquette des 4 pages |
| 7 bis | [scripts/06_render_mockup.py](scripts/06_render_mockup.py), [docs/mockup/](docs/mockup/) | **maquette de rendu** des 4 pages (HTML/PNG), générée depuis SQL Server. Ce n'est **pas** un export Power BI |
| 8 | [docs/tableau_to_powerbi_migration.md](docs/tableau_to_powerbi_migration.md), [scripts/05_export_for_tableau.py](scripts/05_export_for_tableau.py) | mini-migration Tableau → Power BI |
| 9 | [docs/demo_script.md](docs/demo_script.md) | déroulé de la démo de 5 minutes |

## Reproduire

Prérequis : Python 3 (bibliothèque standard seulement, ni pandas ni pyodbc), SQL Server Express avec `sqlcmd`, ~4 Go de disque pour les données brutes.

```
python -I scripts/01_download.py                  # ~3,2 Go
python -I scripts/02a_explore_assignee_names.py   # variantes de noms (2-3 min)
python -I scripts/02b_build_name_mapping.py       # table de correspondance (à relire)
python -I scripts/02_filter_clean.py              # ~4 min
python -I scripts/04_simulate_internal_eval.py    # évaluation SIMULÉE (graine fixe)
python -I scripts/03_load_sqlserver.py --checks   # crée la base patent_demo, charge, contrôle
python -I scripts/05_export_for_tableau.py        # CSV pour Tableau Public
```

Maquette de rendu des 4 pages (facultatif) : exporter les vues `bi.*` en TSV, puis générer le HTML. Les PNG s'obtiennent en ouvrant chaque page dans un navigateur (capture 1280 × 720).

```
sqlcmd -S localhost,1433 -E -C -f 65001 -h -1 -W -s "<tab>" -i data/render/export.sql     -o data/render/patents.tsv
sqlcmd -S localhost,1433 -E -C -f 65001 -h -1 -W -s "<tab>" -i data/render/export_cpc.sql -o data/render/cpc.tsv
python -I scripts/06_render_mockup.py             # écrit docs/mockup/dashboard_mockup.html
```

(`<tab>` : caractère de tabulation.) Le script affiche en fin d'exécution des totaux de contrôle (28 965 brevets, 318 sous-classes, 5 422 « stratégiques », 33 « à abandonner » très cités).

**Connexion Power BI → SQL Server** : serveur `localhost,1433` (TCP/IP activé sur le port fixe 1433), base `patent_demo`, authentification Windows,
et décocher « Utiliser une connexion chiffrée » (certificat auto-signé de SQL Server Express en local).

`03_load_sqlserver.py --print-only` affiche le T-SQL de chargement sans rien exécuter.
Le service SQL Server ne lit pas les dossiers utilisateur : le script copie les CSV dans `C:\ProgramData\patent_demo_load`.

## Règle de simulation de l'évaluation interne (SIMULÉE)

Générée par `scripts/04_simulate_internal_eval.py`, graine aléatoire fixe `20261216` (résultat identique à chaque exécution).
**Ces données ne décrivent aucune évaluation réelle** ; elles démontrent la méthode de croisement.

1. **Couverture** : 60 % des brevets publics sont « évalués » (tirage aléatoire).
2. **Score (1 à 5)** : `3 + 0,6 × z(log(1 + citations reçues)) + bruit N(0 ; 0,9)`, arrondi et borné ; corrélation observée avec les citations ≈ 0,5.
3. **Catégorie** : score ≥ 4 → « stratégique » ; 3 → « à surveiller » ; ≤ 2 → « à abandonner » ; 10 % des cas décalés d'un cran.
4. **Date de revue** : tirage uniforme entre le 01/01/2024 et le 30/06/2026.
5. **Défauts injectés** (traités puis mesurés par les contrôles qualité) : ~2 % de brevets absents des données publiques, ~3 % de doublons, ~4 % d'identifiants mal formatés (espaces, préfixe `US`, virgules).

## Limites

- **Brevets américains uniquement.** Les dépôts hors États-Unis sont absents.
- **Pas d'évaluation interne réelle, pas de coûts.** L'évaluation est simulée pour démontrer la méthode.
- **Données arrêtées au 31/12/2024.**
- **Désambiguïsation des déposants imparfaite.** D'où la table de correspondance explicite. Des variantes ambiguës (Burr-Brown, Qimonda, « TI Group ») sont exclues ; quelques noms mêlent la société et un tiers (4 brevets).
- **Série NXP discontinue avant 2017.** Dans cet échantillon, « NXP USA, Inc. » (ex-Freescale) n'apparaît qu'à partir de 2016 (10 brevets en 2016, 599 en 2017).
  Les brevets Freescale accordés en 2015–2016 ne sont rattachés à aucun nom retenu. Le saut de 301 brevets en 2016 à 895 en 2017 reflète cette rupture, pas une croissance du portefeuille. Cause non investiguée.
- **Citations reçues dépendantes de l'ancienneté.** Un brevet de 2015 a eu neuf ans pour être cité, un brevet de 2024 quelques mois : les citations moyennes des années récentes sont sous-estimées.
  Les auto-citations (23 %) sont comptées.
- **Co-déposants.** Un brevet est compté une fois par entreprise du benchmark ; dans cet échantillon aucun brevet n'est rattaché à deux entreprises du benchmark.

## État d'avancement

Fait et vérifié : chaîne fichiers → SQL Server (comptes, contrôles qualité, chiffres de référence des mesures).

Dans Power BI Desktop (`powerbi/demo.pbix`, fait à la main) :
- **Fait** : connexion SQL Server, 6 requêtes, relations du modèle en étoile, les 12 mesures DAX saisies, page 1 en cours (4 cartes et graphique par entreprise).
  Valeurs déjà relues dans Power BI et conformes aux chiffres SQL : 28 965 brevets, 1,40 citation par brevet, 318 sous-classes CPC, 38,59 % de brevets cités.
- **Pas encore fait** : vérification des autres mesures contre le tableau du §4 de `powerbi/dax_measures.md`, pages 2 à 4 dans Power BI, classeur Tableau `tableau/demo.twbx`,
  captures « avant / après », §6 et §7 de `docs/tableau_to_powerbi_migration.md`.

**Maquette de rendu.** Les 4 pages sont aussi rendues hors Power BI ([docs/mockup/](docs/mockup/), `maquette_page1.png` à `maquette_page4.png`),
à partir des mêmes données. Elles servent d'aperçu et de modèle visuel ; chaque image porte, en bas de page, la mention « Aperçu du tableau de bord – rendu à partir des données SQL Server ».
**Ne pas les présenter comme des captures d'écran Power BI.**

## Livrables à produire à la main

- `powerbi/demo.pbix` ; `tableau/demo.twbx` ; captures dans `tableau/screenshots/`.
- **Plan B** : un PDF des 4 pages du rapport (Power BI : Fichier → Exporter → PDF), à garder à côté du `.pbix` en cas de problème d'ouverture.
  Tant que ce PDF n'existe pas, les PNG de la maquette de rendu peuvent servir d'aperçu, en les nommant « maquette ».

## Source et licence des données

PatentsView / USPTO, release finale du 31/12/2024 ([Zenodo, CC-BY-4.0](https://zenodo.org/records/15058362)).
