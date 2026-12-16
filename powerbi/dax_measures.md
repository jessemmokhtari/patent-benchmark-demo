# Mesures DAX

Données publiques USPTO, échantillon de démonstration (brevets `utility` américains accordés 2015–2024).
Les mesures « SIMULÉ » reposent sur une évaluation **simulée** : elles démontrent la méthode de croisement, jamais une vraie évaluation.

Toutes les mesures se créent dans la table `_Mesures` (voir `power_query_steps.md`). Dossier d'affichage suggéré entre crochets.

> **Statut de vérification.** Les valeurs « attendu » viennent de requêtes SQL exécutées sur SQL Server
> ([sql/04_dax_verification.sql](../sql/04_dax_verification.sql), sortie dans `data/dax_verification_output.txt`).
> Les formules DAX ci-dessous **n'ont pas été exécutées dans Power BI** : à tester par toi, en comparant chaque résultat à la colonne « attendu ».

## Règles de lecture

- Dans les visuels, utiliser **`dim_assignee[entreprise]`**, jamais `fact_patent[entreprise]` (la part du déposant repose sur `ALL(dim_assignee)`).
- Un brevet = une ligne dans `fact_patent`. Par domaine CPC, un brevet est compté dans chacune de ses sous-classes : la somme des lignes d'un tableau par CPC dépasse le nombre de brevets distincts, c'est normal.
- Citations : un brevet de 2024 a eu très peu de temps pour être cité. Les mesures de citations sont **sous-estimées pour les années récentes** (voir « attendu » 2024).

## 1. Volume

### Nb brevets  `[Volume]`
```dax
Nb brevets = COUNTROWS ( fact_patent )
```
Nombre de brevets dans le contexte de filtre courant (une ligne du fait = un brevet).

### Nb brevets (année N-1)  `[Volume]`
```dax
Nb brevets (année N-1) =
CALCULATE ( [Nb brevets], SAMEPERIODLASTYEAR ( dim_date[date] ) )
```
Même mesure, décalée d'un an. Vide en 2015 (pas de 2014 dans l'échantillon). Nécessite la table de dates marquée.

### Évolution sur un an %  `[Volume]`
```dax
Évolution sur un an % =
DIVIDE ( [Nb brevets] - [Nb brevets (année N-1)], [Nb brevets (année N-1)] )
```
Variation par rapport à l'année précédente. `DIVIDE` renvoie vide (au lieu d'une erreur) si N-1 est vide ou nul. Format : pourcentage.
**Attention NXP** : la série est discontinue avant 2017 (voir README, limites) ; ne pas commenter l'évolution 2016→2017.

### Part du déposant %  `[Volume]`
```dax
Part du déposant % =
DIVIDE ( [Nb brevets], CALCULATE ( [Nb brevets], ALL ( dim_assignee ) ) )
```
Poids de l'entreprise parmi les 4, à filtres de date identiques : le dénominateur retire seulement le filtre entreprise.

## 2. Indicateurs externes (publics)

### Citations reçues totales  `[Impact]`
```dax
Citations reçues totales = SUM ( fact_patent[nb_citations_recues] )
```
Nombre de citations reçues de brevets américains accordés jusqu'au 31/12/2024 (auto-citations comprises).

### Citations moyennes par brevet  `[Impact]`
```dax
Citations moyennes par brevet = DIVIDE ( [Citations reçues totales], [Nb brevets] )
```

### Part des brevets cités au moins une fois %  `[Impact]`
```dax
Part des brevets cités au moins une fois % =
DIVIDE (
    CALCULATE ( [Nb brevets], fact_patent[nb_citations_recues] > 0 ),
    [Nb brevets]
)
```

### Nb domaines CPC couverts  `[Largeur technologique]`
```dax
Nb domaines CPC couverts = DISTINCTCOUNT ( bridge_patent_cpc[cpc_subclass] )
```
Nombre de sous-classes CPC distinctes (ex. H01L) touchées par les brevets du contexte : indicateur de largeur technologique.

## 3. Évaluation interne SIMULÉE × indicateurs externes

### Score d'évaluation moyen (SIMULÉ)  `[SIMULÉ]`
```dax
Score d'évaluation moyen (SIMULÉ) = AVERAGE ( dim_evaluation_simulee[score_evaluation_simule] )
```
Moyenne des scores simulés (1 à 5) sur les brevets évalués du contexte. Les brevets sans évaluation sont ignorés.
Le score simulé est volontairement lié aux citations reçues ; il est donc plus bas pour les années récentes, ce qui ne dit rien sur un vrai portefeuille.

### Nb brevets « stratégiques » (SIMULÉ)  `[SIMULÉ]`
```dax
Nb brevets « stratégiques » (SIMULÉ) =
CALCULATE ( [Nb brevets], dim_evaluation_simulee[categorie_simulee] = "stratégique" )
```

### Taux de brevets évalués %  `[SIMULÉ]` (qualité du croisement)
```dax
Taux de brevets évalués % (SIMULÉ) =
DIVIDE ( COUNTROWS ( dim_evaluation_simulee ), [Nb brevets] )
```
Part des brevets publics ayant une évaluation (simulée). Repose sur la relation 1-1 `dim_evaluation_simulee` ↔ `fact_patent`.

### Seuil citations élevées  `[SIMULÉ]` (paramètre)
```dax
Seuil citations élevées = 5
```
Dans cet échantillon, le 90e percentile des citations reçues est 4 : « très cité » = au moins 5 citations.

### Nb brevets « à abandonner » très cités (SIMULÉ)  `[SIMULÉ]`
```dax
Nb brevets « à abandonner » très cités (SIMULÉ) =
VAR seuil = [Seuil citations élevées]
RETURN
    CALCULATE (
        [Nb brevets],
        dim_evaluation_simulee[categorie_simulee] = "à abandonner",
        fact_patent[nb_citations_recues] >= seuil
    )
```
Exemple d'aide à la décision : brevets que l'évaluation simulée voudrait abandonner alors que le monde extérieur les cite beaucoup.
La mesure est dans une variable (`VAR`) parce qu'un filtre `CALCULATE` ne doit pas dépendre directement d'une mesure.

## 4. Vérification : DAX vs SQL

Procédure : sur une page de test, une carte par mesure ; poser les segments **Entreprise** (`dim_assignee[entreprise]`) et **Année** (`dim_date[annee]`) ;
comparer à la colonne « attendu ». Tolérance : arrondi à l'affichage.

| Mesure | Total | NXP | Année 2024 | NXP, année 2024 |
|---|---|---|---|---|
| Nb brevets | 28 965 | 5 162 | 2 483 | 316 |
| Nb brevets (année N-1) | – | – | 2 699 | 426 |
| Évolution sur un an % | – | – | −8,00 % | −25,82 % |
| Part du déposant % | 100 % | 17,82 % | 100 % | 12,73 % |
| Citations reçues totales | 40 634 | 7 330 | 164 | 7 |
| Citations moyennes par brevet | 1,40 | 1,42 | 0,07 | 0,02 |
| Part des brevets cités au moins une fois % | 38,59 % | 42,77 % | 2,78 % | 1,27 % |
| Nb domaines CPC couverts | 318 | 179 | 170 | 60 |
| Score d'évaluation moyen (SIMULÉ) | 2,98 | 2,99 | 2,62 | 2,45 |
| Nb brevets « stratégiques » (SIMULÉ) | 5 422 | 967 | 273 | 27 |
| Taux de brevets évalués % (SIMULÉ) | 59,68 % | 58,80 % | 61,46 % | 60,13 % |
| Nb brevets « à abandonner » très cités (SIMULÉ) | 33 | 9 | 0 | 0 |

« – » : mesure non pertinente dans ce contexte (N-1 sans filtre d'année).

Pour « Nb brevets (année N-1) » et « Évolution », le contexte « Total » n'a pas de sens : prendre une année seule dans le segment.
Les nombres de la colonne « Année 2024 » reposent sur toutes les entreprises ; « NXP, année 2024 » sur NXP seul.

Si un écart apparaît : (1) vérifier la table de dates marquée et « Date/heure automatique » décoché, (2) vérifier le sens des relations
(`power_query_steps.md` §4), (3) vérifier qu'aucun filtre de page ou de visuel ne reste actif.
Documenter l'écart et sa cause dans `docs/tableau_to_powerbi_migration.md` s'il concerne la comparaison avec Tableau.
