/* =====================================================================
   Étape 6 – Requêtes SQL de référence pour vérifier les mesures DAX
   Chaque ligne = une mesure DAX de powerbi/dax_measures.md dans un contexte de filtre donné.
   Dans Power BI : appliquer le même filtre (entreprise, année) et comparer à la colonne « valeur ».
   Données publiques USPTO ; les mesures « SIMULÉ » reposent sur des données simulées.
   Fichier encodé en UTF-8 avec BOM : à ouvrir en UTF-8 dans SSMS.
   ===================================================================== */
USE patent_demo;
GO

-- On matérialise une seule fois (la vue d'évaluation est coûteuse à recalculer à chaque jointure).
DROP TABLE IF EXISTS #f;
SELECT p.patent_id, p.entreprise, d.annee, p.nb_citations_recues,
       e.score_evaluation_simule, e.categorie_simulee
INTO #f
FROM bi.fact_patent AS p
JOIN bi.dim_date    AS d ON d.date_key = p.date_key
LEFT JOIN bi.dim_evaluation_simulee AS e ON e.patent_id = p.patent_id;   -- LEFT JOIN : brevets non évalués conservés
CREATE UNIQUE CLUSTERED INDEX ix_f ON #f(patent_id);
GO

WITH f AS (SELECT * FROM #f),
ctx AS (      -- contextes de filtre testés
    SELECT N'Total' AS contexte, CAST(NULL AS varchar(50)) AS entreprise, CAST(NULL AS int) AS annee UNION ALL
    SELECT N'NXP',               'NXP',  NULL UNION ALL
    SELECT N'Année 2024',        NULL,   2024 UNION ALL
    SELECT N'NXP, année 2024',   'NXP',  2024
),
sel AS (      -- brevets du contexte
    SELECT c.contexte, f.*
    FROM ctx AS c
    JOIN f ON (c.entreprise IS NULL OR f.entreprise = c.entreprise)
          AND (c.annee      IS NULL OR f.annee      = c.annee)
),
prev AS (     -- brevets de l'année précédente (même entreprise) pour N-1
    SELECT c.contexte, COUNT(*) AS nb
    FROM ctx AS c
    JOIN f ON (c.entreprise IS NULL OR f.entreprise = c.entreprise)
          AND c.annee IS NOT NULL AND f.annee = c.annee - 1
    GROUP BY c.contexte
),
tot AS (      -- dénominateur de la part du déposant : toutes entreprises, même année
    SELECT c.contexte, COUNT(*) AS nb
    FROM ctx AS c
    JOIN f ON (c.annee IS NULL OR f.annee = c.annee)
    GROUP BY c.contexte
),
m AS (
    SELECT contexte,
           COUNT(*)                                         AS nb_brevets,
           SUM(nb_citations_recues)                         AS citations,
           SUM(CASE WHEN nb_citations_recues > 0 THEN 1 ELSE 0 END) AS cites_1,
           COUNT(score_evaluation_simule)                   AS nb_evalues,
           AVG(CAST(score_evaluation_simule AS float))      AS score_moyen,
           SUM(CASE WHEN categorie_simulee = N'stratégique' THEN 1 ELSE 0 END) AS nb_strat,
           SUM(CASE WHEN categorie_simulee = N'à abandonner' AND nb_citations_recues >= 5 THEN 1 ELSE 0 END) AS abandon_cites
    FROM sel GROUP BY contexte
),
cpc AS (
    SELECT s.contexte, COUNT(DISTINCT b.cpc_subclass) AS nb_domaines
    FROM sel AS s JOIN bi.bridge_patent_cpc AS b ON b.patent_id = s.patent_id
    GROUP BY s.contexte
)
SELECT mesure, contexte, valeur FROM (
    SELECT N'01 Nb brevets' AS mesure, contexte, CAST(nb_brevets AS float) AS valeur FROM m
    UNION ALL SELECT N'02 Nb brevets (année N-1)', contexte, CAST(nb AS float) FROM prev
    UNION ALL SELECT N'03 Évolution sur un an %', m.contexte, 100.0 * (m.nb_brevets - p.nb) / NULLIF(p.nb, 0) FROM m JOIN prev p ON p.contexte = m.contexte
    UNION ALL SELECT N'04 Part du déposant %', m.contexte, 100.0 * m.nb_brevets / t.nb FROM m JOIN tot t ON t.contexte = m.contexte
    UNION ALL SELECT N'05 Citations moyennes par brevet', contexte, 1.0 * citations / nb_brevets FROM m
    UNION ALL SELECT N'06 Nb domaines CPC couverts', contexte, CAST(nb_domaines AS float) FROM cpc
    UNION ALL SELECT N'07 Citations reçues totales', contexte, CAST(citations AS float) FROM m
    UNION ALL SELECT N'08 Part des brevets cités au moins une fois %', contexte, 100.0 * cites_1 / nb_brevets FROM m
    UNION ALL SELECT N'09 Score d''évaluation moyen (SIMULÉ)', contexte, score_moyen FROM m
    UNION ALL SELECT N'10 Nb brevets stratégiques (SIMULÉ)', contexte, CAST(nb_strat AS float) FROM m
    UNION ALL SELECT N'11 Taux de brevets évalués % (SIMULÉ)', contexte, 100.0 * nb_evalues / nb_brevets FROM m
    UNION ALL SELECT N'12 Nb brevets à abandonner très cités (SIMULÉ, >= 5 citations)', contexte, CAST(abandon_cites AS float) FROM m
) AS r
ORDER BY mesure,
         CASE contexte WHEN N'Total' THEN 1 WHEN N'NXP' THEN 2 WHEN N'Année 2024' THEN 3 ELSE 4 END;
GO
