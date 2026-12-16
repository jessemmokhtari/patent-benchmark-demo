/* =====================================================================
   Étape 4 – Contrôles qualité
   Partie A : données publiques USPTO
   Partie B : croisement avec l'évaluation interne SIMULÉE
   Colonnes : controle | valeur | attendu | statut
   - « attendu » est renseigné quand on connaît la valeur (comptes du script 02_filter_clean.py, ou 0).
   - statut : OK / ECART si attendu renseigné ; INFO sinon.
   Fichier encodé en UTF-8 avec BOM : à ouvrir en UTF-8 dans SSMS.
   Les contrôles de la partie B portent sur des données SIMULÉES.
   ===================================================================== */

USE patent_demo;
GO

/* ===================== PARTIE A - Données publiques ===================== */
WITH c AS (
    -- Comptes de lignes par table (attendus : sorties de 02_filter_clean.py)
    SELECT N'A01 Lignes dbo.patent'          AS controle, (SELECT COUNT(*) FROM dbo.patent)          AS valeur, 28965 AS attendu UNION ALL
    SELECT N'A02 Lignes dbo.assignee',                    (SELECT COUNT(*) FROM dbo.assignee),               59 UNION ALL
    SELECT N'A03 Lignes dbo.patent_assignee',             (SELECT COUNT(*) FROM dbo.patent_assignee),        29774 UNION ALL
    SELECT N'A04 Lignes dbo.patent_cpc',                  (SELECT COUNT(*) FROM dbo.patent_cpc),             60797 UNION ALL
    SELECT N'A05 Lignes dbo.citation',                    (SELECT COUNT(*) FROM dbo.citation),               40634 UNION ALL

    -- Complétude
    SELECT N'A10 Brevets sans déposant',
           (SELECT COUNT(*) FROM dbo.patent p WHERE NOT EXISTS (SELECT 1 FROM dbo.patent_assignee x WHERE x.patent_id = p.patent_id)), 0 UNION ALL
    SELECT N'A11 Brevets sans CPC (1 attendu d''après le filtrage)',
           (SELECT COUNT(*) FROM dbo.patent p WHERE NOT EXISTS (SELECT 1 FROM dbo.patent_cpc x WHERE x.patent_id = p.patent_id)), 1 UNION ALL
    SELECT N'A12 Titres vides ou NULL',
           (SELECT COUNT(*) FROM dbo.patent WHERE patent_title IS NULL OR LTRIM(RTRIM(patent_title)) = N''), 0 UNION ALL

    -- Dates
    SELECT N'A20 Dates d''octroi hors 2015-2024',
           (SELECT COUNT(*) FROM dbo.patent WHERE patent_date < '2015-01-01' OR patent_date > '2024-12-31'), 0 UNION ALL
    SELECT N'A21 Dates d''octroi dans le futur',
           (SELECT COUNT(*) FROM dbo.patent WHERE patent_date > CAST(GETDATE() AS date)), 0 UNION ALL
    SELECT N'A22 Brevets dont la date est absente de bi.dim_date',
           (SELECT COUNT(*) FROM dbo.patent p WHERE NOT EXISTS (SELECT 1 FROM bi.dim_date d WHERE d.[date] = p.patent_date)), 0 UNION ALL

    -- Doublons et grain du fait
    SELECT N'A30 Doublons de patent_id dans bi.fact_patent (lignes - brevets distincts)',
           (SELECT COUNT(*) - COUNT(DISTINCT patent_id) FROM bi.fact_patent), 0 UNION ALL
    SELECT N'A31 Brevets rattachés à plusieurs entreprises du benchmark',
           (SELECT COUNT(*) FROM (SELECT x.patent_id
                                  FROM dbo.patent_assignee x JOIN dbo.assignee a ON a.assignee_id = x.assignee_id
                                  GROUP BY x.patent_id HAVING COUNT(DISTINCT a.canonical_name) > 1) t), 0 UNION ALL
    SELECT N'A32 Lignes de bi.fact_patent - lignes de dbo.patent',
           (SELECT (SELECT COUNT(*) FROM bi.fact_patent) - (SELECT COUNT(*) FROM dbo.patent)), 0 UNION ALL

    -- Citations
    SELECT N'A40 Citations dont le brevet cité est absent de dbo.patent',
           (SELECT COUNT(*) FROM dbo.citation c2 WHERE NOT EXISTS (SELECT 1 FROM dbo.patent p WHERE p.patent_id = c2.cited_patent_id)), 0 UNION ALL
    SELECT N'A41 Brevet qui se cite lui-même',
           (SELECT COUNT(*) FROM dbo.citation WHERE citing_patent_id = cited_patent_id), 0 UNION ALL
    SELECT N'A42 Citations entre brevets de la MÊME entreprise (auto-citations, comptées)',
           (SELECT COUNT(*) FROM dbo.citation c3
              JOIN bi.fact_patent fc ON fc.patent_id = c3.cited_patent_id
              JOIN bi.fact_patent fi ON fi.patent_id = c3.citing_patent_id
             WHERE fc.entreprise = fi.entreprise), NULL UNION ALL
    SELECT N'A43 Somme des citations reçues (fact) - lignes dbo.citation',
           (SELECT (SELECT SUM(nb_citations_recues) FROM bi.fact_patent) - (SELECT COUNT(*) FROM dbo.citation)), 0
)
SELECT controle, valeur, attendu,
       CASE WHEN attendu IS NULL THEN N'INFO'
            WHEN valeur = attendu THEN N'OK' ELSE N'ECART' END AS statut
FROM c
ORDER BY controle;
GO

-- Répartition par entreprise (information ; à comparer avec le filtrage Python)
SELECT entreprise, COUNT(*) AS nb_brevets, SUM(nb_citations_recues) AS citations_recues
FROM bi.fact_patent
GROUP BY entreprise
ORDER BY nb_brevets DESC;
GO

/* ===================== PARTIE B - Croisement avec l'évaluation SIMULÉE ===================== */
WITH b AS (
    SELECT N'B01 Lignes brutes interne.evaluation_interne_SIMULEE (SIMULÉ)' AS controle,
           (SELECT COUNT(*) FROM interne.evaluation_interne_SIMULEE) AS valeur, CAST(NULL AS int) AS attendu UNION ALL
    SELECT N'B02 Identifiants mal formatés (brut <> normalisé : espaces, casse, virgules, préfixe US)',
           -- DATALENGTH : SQL Server ignore les espaces de fin dans une comparaison (= / <>), il faut comparer les longueurs.
           -- BIN2 : comparaison sensible à la casse.
           (SELECT COUNT(*) FROM interne.v_evaluation_normalisee
             WHERE DATALENGTH(patent_id_brut) <> DATALENGTH(patent_id_norm)
                OR patent_id_brut COLLATE Latin1_General_BIN2 <> patent_id_norm), NULL UNION ALL
    SELECT N'B03 Identifiants NULL ou vides',
           (SELECT COUNT(*) FROM interne.v_evaluation_normalisee WHERE patent_id_norm IS NULL OR patent_id_norm = ''), NULL UNION ALL
    SELECT N'B04 Identifiants normalisés distincts',
           (SELECT COUNT(DISTINCT patent_id_norm) FROM interne.v_evaluation_normalisee WHERE patent_id_norm <> ''), NULL UNION ALL
    SELECT N'B05 Doublons d''évaluation (lignes - identifiants distincts)',
           (SELECT COUNT(*) - COUNT(DISTINCT patent_id_norm) FROM interne.v_evaluation_normalisee WHERE patent_id_norm <> ''), NULL UNION ALL
    SELECT N'B06 Brevets évalués introuvables dans les données publiques (distincts)',
           (SELECT COUNT(DISTINCT v.patent_id_norm) FROM interne.v_evaluation_normalisee v
             WHERE v.patent_id_norm <> '' AND NOT EXISTS (SELECT 1 FROM dbo.patent p WHERE p.patent_id = v.patent_id_norm)), NULL UNION ALL
    SELECT N'B07 Brevets évalués retrouvés dans les données publiques (distincts)',
           (SELECT COUNT(DISTINCT v.patent_id_norm) FROM interne.v_evaluation_normalisee v
             WHERE EXISTS (SELECT 1 FROM dbo.patent p WHERE p.patent_id = v.patent_id_norm)), NULL UNION ALL
    SELECT N'B08 Brevets publics sans évaluation',
           (SELECT COUNT(*) FROM dbo.patent p WHERE NOT EXISTS (SELECT 1 FROM bi.dim_evaluation_simulee e WHERE e.patent_id = p.patent_id)), NULL UNION ALL
    SELECT N'B09 Scores invalides (hors 1-5 ou NULL), lignes écartées de la dimension',
           (SELECT COUNT(*) FROM interne.v_evaluation_normalisee WHERE score_evaluation_simule IS NULL OR score_evaluation_simule NOT BETWEEN 1 AND 5), NULL UNION ALL
    SELECT N'B10 Catégories hors liste (stratégique / à surveiller / à abandonner)',
           (SELECT COUNT(*) FROM interne.v_evaluation_normalisee
             WHERE categorie_simulee IS NULL
                OR categorie_simulee NOT IN (N'stratégique', N'à surveiller', N'à abandonner')), NULL UNION ALL
    SELECT N'B11 Dates de revue NULL ou dans le futur',
           (SELECT COUNT(*) FROM interne.v_evaluation_normalisee
             WHERE date_revue_simulee IS NULL OR date_revue_simulee > CAST(GETDATE() AS date)), NULL UNION ALL
    SELECT N'B12 Doublons restants dans bi.dim_evaluation_simulee (doit être 0)',
           (SELECT COUNT(*) - COUNT(DISTINCT patent_id) FROM bi.dim_evaluation_simulee), 0
)
SELECT controle, valeur, attendu,
       CASE WHEN attendu IS NULL THEN N'INFO'
            WHEN valeur = attendu THEN N'OK' ELSE N'ECART' END AS statut
FROM b
ORDER BY controle;
GO

-- Taux de correspondance (SIMULÉ) : à reporter dans docs/data_quality_report.md
SELECT
    N'Taux de correspondance des identifiants évalués (SIMULÉ)' AS indicateur,
    CAST(100.0 * SUM(CASE WHEN p.patent_id IS NOT NULL THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0) AS decimal(5,2)) AS valeur_pct
FROM (SELECT DISTINCT patent_id_norm FROM interne.v_evaluation_normalisee WHERE patent_id_norm <> '') AS v
LEFT JOIN dbo.patent AS p ON p.patent_id = v.patent_id_norm
UNION ALL
SELECT
    N'Taux de brevets publics évalués (SIMULÉ)',
    CAST(100.0 * (SELECT COUNT(*) FROM bi.dim_evaluation_simulee) / NULLIF((SELECT COUNT(*) FROM dbo.patent), 0) AS decimal(5,2));
GO
