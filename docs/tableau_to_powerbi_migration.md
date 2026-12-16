# Migration Tableau → Power BI (mini-migration de démonstration)

Données publiques USPTO, échantillon de démonstration (brevets `utility` américains accordés 2015–2024, 4 entreprises).
La migration porte uniquement sur des données publiques : aucune donnée SIMULÉE ni interne n'est utilisée dans Tableau.

> Les sections marquées **« À COMPLÉTER »** se remplissent après la vraie migration. Je n'y ai pas écrit de résultats à ta place.

## 1. Ma méthode en 3 étapes

1. **Comprendre l'usage de chaque rapport.** À qui sert-il, quelle décision, quels filtres, quelle fréquence d'actualisation ?
   Lister les feuilles, les tableaux de bord, les champs calculés, les paramètres, les filtres et les sources.
   Supprimer ce qui n'est plus utilisé avant de migrer (ne pas porter du bruit).
2. **Reconstruire le modèle et le DAX.** Reprendre la source dans SQL Server, construire un modèle en étoile propre
   (relations, table de dates, table de liaison), puis traduire chaque champ calculé en mesure DAX.
   Choisir le meilleur visuel Power BI, pas seulement le visuel équivalent.
3. **Comparer les chiffres des deux outils avant validation.** Mêmes filtres, mêmes périodes, mêmes totaux ;
   chaque écart est expliqué par écrit (cause, correction ou décision) avant que l'utilisateur ne bascule.
   Ne pas désactiver l'ancien rapport tant que les chiffres ne sont pas identiques.

## 2. Tableau d'équivalences

| Tableau | Power BI | Point d'attention |
|---|---|---|
| Worksheet (feuille) | Visuel | un visuel Power BI peut regrouper ce qui demandait plusieurs feuilles |
| Dashboard | Page du rapport | la mise en page se refait ; les actions de filtre deviennent des interactions entre visuels |
| Story | Signets + navigation par boutons | |
| Champ calculé (calculated field) | Mesure DAX, ou colonne calculée | une mesure se recalcule selon le contexte de filtre ; une colonne se calcule à l'actualisation |
| `COUNTD([patent_id])` | `DISTINCTCOUNT` ou `COUNTROWS` d'une table à une ligne par brevet | |
| Expression LOD (`FIXED`) | `CALCULATE` avec `ALL` / `ALLEXCEPT` | ex. part du déposant : `ALL(dim_assignee)` |
| Paramètre | Paramètre « Et si » ou mesure constante | ex. `[Seuil citations élevées]` |
| Filtre de feuille / de contexte | Filtre de visuel / de page / de rapport, ou segment | |
| Extract (`.hyper`) | Mode **Importer** | données copiées, actualisation planifiée |
| Connexion directe (live) | **DirectQuery** | requêtes envoyées à la source à chaque interaction |
| Relations (modèle logique) | Relations du modèle | Tableau choisit la jointure selon l'analyse ; Power BI fixe cardinalité et sens du filtre à l'avance |
| Jointure physique (join) | Fusion de requêtes (Power Query) | à éviter pour un fait + une table de liaison : risque de doubles comptages |

## 3. Données pour Tableau Public

Tableau Public ne se connecte pas à SQL Server : on lui fournit des fichiers, générés par
[scripts/05_export_for_tableau.py](../scripts/05_export_for_tableau.py) depuis les mêmes fichiers nettoyés que ceux chargés dans SQL Server.

| Fichier | Grain | Équivalent Power BI / SQL |
|---|---|---|
| `tableau/data/patents.csv` (28 965 lignes) | un brevet | `bi.fact_patent` + année |
| `tableau/data/patent_cpc.csv` (60 797 lignes) | un brevet × une sous-classe CPC | `bi.bridge_patent_cpc` + `bi.dim_cpc` |

Vérifié : ces CSV donnent exactement les mêmes totaux que SQL Server (par entreprise, par section CPC × entreprise, lignes et sous-classes CPC).

Dans Tableau : connecter `patents.csv`, puis glisser `patent_cpc.csv` pour créer une **relation** sur `patent_id`
(ne pas faire de jointure physique : voir le piège du §5).
Attention : Tableau Public est conçu pour publier sur le web public (une sauvegarde locale en `.twbx` existe selon la version, à vérifier dans ton installation). Ces données sont publiques, mais **n'y mettre aucune donnée simulée ni interne**.

## 4. Les deux visuels à migrer

### Visuel 1 – Brevets par année et par entreprise (avec champ calculé)

- **Tableau** : feuille avec `annee` en colonnes, `Nb brevets` en lignes, `entreprise` en couleur (courbes).
  Champs calculés à créer :
  - `Nb brevets` = `COUNTD([patent_id])`
  - `Part cités au moins une fois %` = `SUM(IF [nb_citations_recues] > 0 THEN 1 ELSE 0 END) / COUNTD([patent_id])`
- **Power BI** : visuel en courbes sur `dim_date[annee]` × `dim_assignee[entreprise]`, avec les mesures existantes
  `[Nb brevets]` et `[Part des brevets cités au moins une fois %]` ([dax_measures.md](../powerbi/dax_measures.md)).
  Amélioration possible : segments synchronisés, étiquettes de données, info-bulle avec `[Évolution sur un an %]`.

**Chiffres à retrouver dans les deux outils** (brevets distincts) :

| Année | Infineon | NXP | STMicroelectronics | Texas Instruments |
|---|---|---|---|---|
| 2015 | 774 | 285 | 786 | 823 |
| 2016 | 923 | 301 | 808 | 911 |
| 2017 | 1 028 | 895 | 740 | 941 |
| 2018 | 870 | 696 | 711 | 790 |
| 2019 | 849 | 646 | 741 | 894 |
| 2020 | 749 | 649 | 638 | 1 148 |
| 2021 | 597 | 479 | 597 | 970 |
| 2022 | 583 | 469 | 582 | 910 |
| 2023 | 623 | 426 | 673 | 977 |
| 2024 | 559 | 316 | 641 | 967 |
| **Total** | **7 555** | **5 162** | **6 917** | **9 331** |

Total général : 28 965 brevets. Part des brevets cités au moins une fois (tous millésimes) :
Texas Instruments 37,08 % · Infineon 39,77 % · STMicroelectronics 36,23 % · NXP 42,77 % · ensemble 38,59 %.

### Visuel 2 – Brevets par section CPC et par entreprise

- **Tableau** : barres empilées, `cpc_section_libelle` en lignes, `Nb brevets` en colonnes, `entreprise` en couleur,
  avec la relation `patents` ↔ `patent_cpc` sur `patent_id`.
- **Power BI** : barres empilées sur `dim_cpc[cpc_section_libelle]` × `dim_assignee[entreprise]` avec `[Nb brevets]`
  (relation fait ↔ table de liaison dans les deux sens, voir [power_query_steps.md](../powerbi/power_query_steps.md) §4).

**Chiffres à retrouver dans les deux outils** (brevets distincts par section et entreprise) :

| Section CPC | Infineon | NXP | STMicroelectronics | Texas Instruments |
|---|---|---|---|---|
| A – Besoins courants de la vie | 40 | 42 | 90 | 86 |
| B – Techniques industrielles, transports | 648 | 214 | 596 | 380 |
| C – Chimie, métallurgie | 135 | 20 | 68 | 86 |
| D – Textiles, papier | 2 | 1 | 5 | 0 |
| E – Constructions fixes | 0 | 2 | 6 | 6 |
| F – Mécanique, éclairage, chauffage, armement | 34 | 24 | 64 | 54 |
| G – Physique | 2 587 | 2 486 | 3 539 | 4 145 |
| H – Électricité | 6 160 | 3 920 | 5 097 | 6 996 |
| Y – Nouvelles technologies transversales | 753 | 397 | 641 | 933 |

La somme de ce tableau est **40 257**, supérieure aux 28 965 brevets : un brevet compte dans chacune de ses sections. C'est attendu.

## 5. Écarts à surveiller (hypothèses à vérifier, pas des constats)

- **Piège du double comptage.** Si on **joint** `patents` et `patent_cpc` (au lieu d'une relation) et qu'on compte les lignes avec `COUNT`, un brevet est compté une fois par sous-classe. Tableau : utiliser `COUNTD([patent_id])`. Power BI : le modèle évite le piège (fait + table de liaison, `COUNTROWS(fact_patent)`).
- **Total par domaine ≠ total des brevets** : normal (voir ci-dessus). Un total « Total général » sur le visuel 2 doit rester le total distinct (28 965).
- **Années** : Tableau calcule l'année depuis `patent_date`, Power BI depuis `dim_date[annee]` ; les deux doivent donner les mêmes comptes. Un écart signalerait un problème de table de dates ou de filtre.
- **Pourcentages** : comparer les valeurs non arrondies (Tableau et Power BI arrondissent à l'affichage selon leurs formats).
- **Nulls et filtres résiduels** : vérifier qu'aucun filtre de feuille, de page ou de classeur ne reste actif d'un côté.

## 6. Comparaison des chiffres – À COMPLÉTER

| Contrôle | Tableau | Power BI | Écart | Cause / décision |
|---|---|---|---|---|
| Total brevets (28 965) | | | | |
| NXP, total (5 162) | | | | |
| 2024, toutes entreprises (2 483) | | | | |
| NXP 2024 (316) | | | | |
| Part cités ≥ 1, NXP (42,77 %) | | | | |
| Section H, Texas Instruments (6 996) | | | | |
| Section G, NXP (2 486) | | | | |

## 7. Retour d'expérience – À COMPLÉTER après la mini-migration

- **Ce qui a été simple :**
- **Ce qui a demandé d'adapter :**
- **Vérification des chiffres** (écarts trouvés, cause, correction) :
- **Ce que je ferais différemment sur un vrai parc de rapports :**

## 8. Livrables

- `tableau/demo.twbx` : 1 ou 2 visuels dans Tableau Public (données publiques uniquement).
- `tableau/screenshots/` : captures « avant (Tableau) » et « après (Power BI) », nommées `visuel1_avant.png`, `visuel1_apres.png`, etc.
- Ce document complété (§6 et §7).
