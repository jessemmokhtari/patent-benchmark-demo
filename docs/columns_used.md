# Colonnes utilisées – PatentsView (brevets accordés)

Livrable de l'étape 1. Source : *Data Download Dictionary for Granted Patent Data* (PatentsView / USPTO),
copie dans `docs/source/Granted_Data_Dictionary_PatentsView.pdf`.
Données : release finale du 31/12/2024, [Zenodo 10.5281/zenodo.15058362](https://zenodo.org/records/15058362), licence CC-BY-4.0.

> Les noms de colonnes viennent du **dictionnaire**. Ils seront revérifiés sur l'en-tête réel de chaque TSV
> au téléchargement (`01_download.py` affichera les en-têtes).
> Données publiques USPTO uniquement : aucune donnée interne NXP.

## Fichiers à télécharger

| Fichier | Taille zippée | Rôle dans la démo |
|---|---|---|
| `g_patent.tsv.zip` | 223 Mo | table des brevets (fait central) |
| `g_assignee_disambiguated.tsv.zip` | 347 Mo | déposant de chaque brevet |
| `g_cpc_current.tsv.zip` | 485 Mo | domaines technologiques |
| `g_us_patent_citation.tsv.zip` | 2,16 Go | citations reçues (impact) |

Total : ~3,2 Go zippés.

## 1. `g_patent` → table SQL `patent`

| Colonne | Type | Usage |
|---|---|---|
| `patent_id` | varchar(20) | **clé** (texte : peut contenir des lettres, ex. `D…`, `PP…`, `RE…`) |
| `patent_type` | varchar(100) | filtre (voir décision A) |
| `patent_date` | date | date d'octroi → `dim_date`, filtre 2015–2024 |
| `patent_title` | texte | libellé, tableau « à abandonner mais très cités » |
| `withdrawn` | int | filtre : garder `0` (brevets retirés exclus) |

Écartées : `wipo_kind`, `num_claims`, `filename` (non utiles pour la démo).

## 2. `g_assignee_disambiguated` → tables `assignee` et `patent_assignee`

| Colonne | Type | Usage |
|---|---|---|
| `patent_id` | varchar(20) | lien vers `patent` |
| `assignee_sequence` | int (débute à 0) | ordre des déposants d'un brevet |
| `assignee_id` | varchar(36) | identifiant désambiguïsé PatentsView |
| `disambig_assignee_organization` | varchar(256) | **nom d'organisation à harmoniser** (NXP, Infineon, STMicroelectronics, Texas Instruments) |

Écartées : noms/prénoms individuels, `assignee_type`, `location_id`.

## 3. `g_cpc_current` → table SQL `patent_cpc`

| Colonne | Type | Usage |
|---|---|---|
| `patent_id` | varchar(20) | lien vers `patent` |
| `cpc_sequence` | int (débute à 0) | ordre |
| `cpc_section` | varchar(10) | niveau 1 (ex. `H`) |
| `cpc_class` | varchar(20) | niveau 2, 3 caractères (ex. `H01`) |
| `cpc_subclass` | varchar(20) | niveau 3, 4 caractères (ex. **`H01L`**) |
| `cpc_type` | varchar(36) | inventional / additional (voir décision C) |

Écartée : `cpc_group` (trop fin, explose le nombre de valeurs).

Les libellés du dictionnaire sont décalés (« cpc_class = subsection id », « cpc_subclass = group id »). Les exemples montrent
`cpc_class = A63` et `cpc_subclass = A63B`. Le « H01L » cité dans le plan est donc dans **`cpc_subclass`**, à vérifier sur les vraies données.
Les libellés lisibles des domaines viennent de `g_cpc_title` (6 Mo, optionnel).

## 4. `g_us_patent_citation` → table SQL `citation`

| Colonne | Type | Usage |
|---|---|---|
| `patent_id` | varchar(20) | brevet **qui cite** |
| `citation_patent_id` | varchar(20) | brevet **cité** |

Écartées : `citation_sequence`, `citation_date`, `record_name`, `wipo_kind`, `citation_category`.

Sens : les « citations reçues » d'un de nos brevets = nombre de lignes où `citation_patent_id` = ce brevet.
Le fichier est filtré à la volée : on ne garde que les lignes dont `citation_patent_id` est dans notre ensemble de brevets.
Les citants peuvent être n'importe quel brevet américain, pas seulement ceux des 4 entreprises.

## Décisions à valider

- **A. Type de brevet.** Proposition : garder `utility` seulement, pour comparer des brevets comparables (les `design`, `plant`, `reissue` sont exclus).
- **B. Co-déposants.** Un brevet peut avoir plusieurs déposants (`assignee_sequence`). Proposition : relation `patent_assignee` plusieurs-à-plusieurs. Pour la vue en étoile, un brevet est compté pour chaque entreprise du benchmark qui le détient. À documenter : la somme des brevets par entreprise peut dépasser le nombre de brevets distincts.
- **C. Type CPC.** Proposition : garder `inventional` et `additional`, avec `cpc_type` conservé pour pouvoir filtrer plus tard.
- **D. Période.** Release arrêtée au 31/12/2024, donc 2015–2024 (10 ans).

## Limites déjà connues

- Brevets américains uniquement ; les dépôts hors États-Unis sont absents.
- Désambiguïsation des déposants imparfaite : plusieurs noms pour une même entreprise, d'où la table de correspondance explicite à l'étape 2.
- Le `_README.pdf` de Zenodo est en réalité le même dictionnaire (`docs/source/README_zenodo_patentsview.pdf`) ; il n'apporte rien de plus.
