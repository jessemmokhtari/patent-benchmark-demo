# Power BI – connexion, Power Query et modèle

À faire à la main dans Power BI Desktop. Données publiques USPTO, échantillon de démonstration ;
la table d'évaluation est **SIMULÉE**. Les vues du schéma `bi` (SQL Server) ont déjà mis les données en forme
(étoile, nettoyage, citations reçues) : Power Query ne fait donc que se connecter, typer et nommer.

## 1. Connexion à SQL Server

1. **Accueil → Obtenir les données → SQL Server**.
2. **Serveur** : `localhost\SQLEXPRESS` (ou `.\SQLEXPRESS`). **Base de données** : `patent_demo`.
3. **Mode** : **Importer** (pas DirectQuery : 6 petites tables, et l'import permet toute la puissance du DAX).
4. **Authentification** : *Windows* (compte actuel).
5. Dans le navigateur, cocher les **6 vues du schéma `bi`** :
   `fact_patent`, `dim_date`, `dim_assignee`, `dim_cpc`, `bridge_patent_cpc`, `dim_evaluation_simulee`.
   Ne pas cocher les tables `dbo` ni `interne` : tout passe par les vues.
6. **Transformer les données** (pas « Charger » directement) pour appliquer les étapes ci-dessous.

Si Power BI affiche une erreur de certificat (« la chaîne de certificats n'est pas approuvée ») : SQL Server Express utilise un
certificat auto-signé. Dans **Fichier → Options → Paramètres de la source de données**, modifier les autorisations de la source
et décocher **Chiffrer les connexions**, ou cocher « Approuver le certificat du serveur » si l'option est proposée.
À mentionner en entretien comme réglage de poste de développement, pas de production.

## 2. Code M (éditeur avancé)

Le plus simple est de coller ce code par requête (Accueil → Éditeur avancé). `Source` est identique partout.

```m
// fact_patent
let
    Source = Sql.Database("localhost\SQLEXPRESS", "patent_demo"),
    Brut = Source{[Schema = "bi", Item = "fact_patent"]}[Data],
    Types = Table.TransformColumnTypes(Brut, {
        {"patent_id", type text}, {"date_key", Int64.Type}, {"entreprise", type text},
        {"patent_title", type text}, {"nb_citations_recues", Int64.Type}, {"nb_sous_classes_cpc", Int64.Type}})
in
    Types
```

```m
// dim_date
let
    Source = Sql.Database("localhost\SQLEXPRESS", "patent_demo"),
    Brut = Source{[Schema = "bi", Item = "dim_date"]}[Data],
    Types = Table.TransformColumnTypes(Brut, {
        {"date_key", Int64.Type}, {"date", type date}, {"annee", Int64.Type},
        {"trimestre_num", Int64.Type}, {"trimestre", type text}, {"mois_num", Int64.Type}, {"mois", type text}})
in
    Types
```

```m
// dim_assignee
let
    Source = Sql.Database("localhost\SQLEXPRESS", "patent_demo"),
    Brut = Source{[Schema = "bi", Item = "dim_assignee"]}[Data],
    Types = Table.TransformColumnTypes(Brut, {{"entreprise", type text}, {"nb_variantes_nom", Int64.Type}})
in
    Types
```

```m
// dim_cpc
let
    Source = Sql.Database("localhost\SQLEXPRESS", "patent_demo"),
    Brut = Source{[Schema = "bi", Item = "dim_cpc"]}[Data],
    Types = Table.TransformColumnTypes(Brut, {
        {"cpc_subclass", type text}, {"cpc_class", type text}, {"cpc_section", type text}, {"cpc_section_libelle", type text}})
in
    Types
```

```m
// bridge_patent_cpc
let
    Source = Sql.Database("localhost\SQLEXPRESS", "patent_demo"),
    Brut = Source{[Schema = "bi", Item = "bridge_patent_cpc"]}[Data],
    Types = Table.TransformColumnTypes(Brut, {{"patent_id", type text}, {"cpc_subclass", type text}})
in
    Types
```

```m
// dim_evaluation_simulee  (DONNÉES SIMULÉES)
let
    Source = Sql.Database("localhost\SQLEXPRESS", "patent_demo"),
    Brut = Source{[Schema = "bi", Item = "dim_evaluation_simulee"]}[Data],
    Types = Table.TransformColumnTypes(Brut, {
        {"patent_id", type text}, {"score_evaluation_simule", Int64.Type}, {"categorie_simulee", type text},
        {"date_revue_simulee", type date}, {"source_donnee", type text}})
in
    Types
```

Dès que les 6 requêtes sont créées, **Fermer et appliquer**.

## 3. Contrôle du chargement (avant de construire le modèle)

Dans Power Query, onglet **Affichage → Profil de colonne basé sur le jeu de données entier** : les nombres de lignes doivent être :

| Requête | Lignes attendues |
|---|---|
| `fact_patent` | 28 965 |
| `dim_date` | 3 653 |
| `dim_assignee` | 4 |
| `dim_cpc` | 318 (sous-classes CPC distinctes ; relevé dans Power BI, identique au SQL) |
| `bridge_patent_cpc` | 60 797 |
| `dim_evaluation_simulee` | 17 287 (SIMULÉ) |

## 4. Modèle en étoile

Vue **Modèle**. Power BI crée parfois des relations automatiques : les supprimer toutes, puis créer celles-ci.

| De (côté « 1 ») | Vers (côté « plusieurs ») | Cardinalité | Sens du filtre | Remarque |
|---|---|---|---|---|
| `dim_date[date_key]` | `fact_patent[date_key]` | 1 → * | simple | calendrier |
| `dim_assignee[entreprise]` | `fact_patent[entreprise]` | 1 → * | simple | les 4 entreprises |
| `dim_cpc[cpc_subclass]` | `bridge_patent_cpc[cpc_subclass]` | 1 → * | simple | |
| `fact_patent[patent_id]` | `bridge_patent_cpc[patent_id]` | 1 → * | **les deux** | seule exception, voir ci-dessous |
| `dim_evaluation_simulee[patent_id]` | `fact_patent[patent_id]` | 1 ↔ 1 | **les deux** (imposé par Power BI pour 1-1) | évaluation SIMULÉE |

Pourquoi deux relations « dans les deux sens » seulement :
- **Brevets × CPC** : un brevet a plusieurs sous-classes (relation plusieurs-à-plusieurs, d'où la table de liaison).
  Pour qu'un filtre sur `dim_cpc` réduise les brevets, il doit remonter de la liaison vers le fait : filtre dans les deux sens sur cette seule relation.
  Il n'y a pas de cycle : aucune autre voie ne relie `dim_cpc` au fait.
- **Évaluation SIMULÉE** : Power BI force le filtre dans les deux sens sur une relation un-à-un ; c'est inoffensif ici.

Toutes les autres relations restent à sens unique (de la dimension vers le fait).

### Table de dates

1. Sélectionner `dim_date` → **Outils de table → Marquer comme table de dates** → colonne **`date`**.
2. **Fichier → Options → Paramètres actuels → Chargement des données → Intelligence temporelle** : décocher
   **« Date/heure automatique »** (sinon Power BI crée des tables de dates cachées qui faussent le DAX).
3. Trier **`mois`** par **`mois_num`** et **`trimestre`** par **`trimestre_num`** (Outils de colonne → Trier par colonne).

### Masquer et nommer

- **Masquer** : `bridge_patent_cpc` (toute la table), et dans `fact_patent` : `date_key`, `entreprise`, `patent_id`.
  Les visuels utilisent **toujours `dim_assignee[entreprise]`**, jamais `fact_patent[entreprise]`
  (la mesure « Part du déposant % » repose sur `ALL(dim_assignee)`).
- **Résumer par → Aucun** pour toutes les clés et pour `nb_citations_recues` (on utilise des mesures).
- Créer une table vide `_Mesures` (Saisir des données) pour y ranger les mesures, puis la renommer comme on veut ; voir `dax_measures.md`.

## 5. Ce que Power BI ne doit pas faire

- Pas de relation entre `dim_evaluation_simulee` et une autre table que `fact_patent`.
- Pas de calcul de score, de catégorie ou de citations dans Power Query : tout vient des vues SQL, pour que les chiffres soient vérifiables en SQL.
- Pas de mélange avec des données internes réelles : cette démo ne contient que des données publiques et une évaluation SIMULÉE.
