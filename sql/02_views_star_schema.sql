/* =====================================================================
   Étape 3 – Vues du modèle en étoile (schéma bi) pour Power BI
   Grain du fait : une ligne par brevet.
     bi.fact_patent              fait (nb de citations reçues, nb de sous-classes CPC)
     bi.dim_date                 calendrier 2015-2024 (à marquer « table de dates » dans Power BI)
     bi.dim_assignee             les 4 entreprises (nom canonique)
     bi.dim_cpc                  sous-classes CPC
     bi.bridge_patent_cpc        liaison brevet - CPC (un brevet a plusieurs sous-classes)
     bi.dim_evaluation_simulee   évaluation interne SIMULÉE, nettoyée, 1 ligne max par brevet
   Fichier encodé en UTF-8 avec BOM : à ouvrir en UTF-8 dans SSMS.
   Données publiques USPTO ; la dimension d'évaluation est SIMULÉE.
   ===================================================================== */

USE patent_demo;
GO

/* ---------- Dimension date ---------- */
CREATE OR ALTER VIEW bi.dim_date AS
WITH n AS (
    -- 3 653 jours = du 01/01/2015 au 31/12/2024 inclus
    SELECT TOP (3653) ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) - 1 AS i
    FROM sys.all_objects AS a CROSS JOIN sys.all_objects AS b
)
SELECT
    CONVERT(int, CONVERT(char(8), d.dt, 112)) AS date_key,        -- AAAAMMJJ
    d.dt                                      AS [date],
    YEAR(d.dt)                                AS annee,
    DATEPART(quarter, d.dt)                   AS trimestre_num,
    CONCAT(N'T', DATEPART(quarter, d.dt))     AS trimestre,
    MONTH(d.dt)                               AS mois_num,
    DATENAME(month, d.dt)                     AS mois
FROM n
CROSS APPLY (SELECT DATEADD(day, n.i, CAST('2015-01-01' AS date)) AS dt) AS d;
GO

/* ---------- Dimension entreprise (niveau nom canonique) ---------- */
CREATE OR ALTER VIEW bi.dim_assignee AS
SELECT
    canonical_name AS entreprise,
    COUNT(*)       AS nb_variantes_nom      -- nombre de variantes de nom regroupées
FROM dbo.assignee
GROUP BY canonical_name;
GO

/* ---------- Dimension CPC (sous-classe, ex. H01L) ---------- */
CREATE OR ALTER VIEW bi.dim_cpc AS
SELECT
    cpc_subclass,
    MIN(cpc_class)   AS cpc_class,
    MIN(cpc_section) AS cpc_section,
    CASE MIN(cpc_section)
        WHEN 'A' THEN N'A - Besoins courants de la vie'
        WHEN 'B' THEN N'B - Techniques industrielles, transports'
        WHEN 'C' THEN N'C - Chimie, métallurgie'
        WHEN 'D' THEN N'D - Textiles, papier'
        WHEN 'E' THEN N'E - Constructions fixes'
        WHEN 'F' THEN N'F - Mécanique, éclairage, chauffage, armement'
        WHEN 'G' THEN N'G - Physique'
        WHEN 'H' THEN N'H - Électricité'
        WHEN 'Y' THEN N'Y - Nouvelles technologies transversales'
        ELSE N'Autre'
    END AS cpc_section_libelle
FROM dbo.patent_cpc
GROUP BY cpc_subclass;
GO

/* ---------- Table de liaison brevet - CPC ----------
   Évite les doubles comptages : on compte les brevets via DISTINCTCOUNT(patent_id) côté DAX. */
CREATE OR ALTER VIEW bi.bridge_patent_cpc AS
SELECT patent_id, cpc_subclass
FROM dbo.patent_cpc;
GO

/* ---------- Fait brevet ----------
   Un brevet = une ligne, à condition qu'il soit rattaché à UNE seule entreprise du benchmark
   (vérifié dans 03_quality_checks.sql : 0 brevet multi-entreprises dans cet échantillon).
   Plusieurs variantes d'un même nom (ex. NXP B.V. et NXP USA) sont ramenées à une seule ligne (DISTINCT). */
CREATE OR ALTER VIEW bi.fact_patent AS
WITH pa AS (
    SELECT DISTINCT x.patent_id, a.canonical_name
    FROM dbo.patent_assignee AS x
    JOIN dbo.assignee        AS a ON a.assignee_id = x.assignee_id
),
cit AS (
    SELECT cited_patent_id AS patent_id, COUNT(*) AS nb
    FROM dbo.citation
    GROUP BY cited_patent_id
),
cpc AS (
    SELECT patent_id, COUNT(*) AS nb
    FROM dbo.patent_cpc
    GROUP BY patent_id
)
SELECT
    p.patent_id,
    CONVERT(int, CONVERT(char(8), p.patent_date, 112)) AS date_key,
    pa.canonical_name                                   AS entreprise,
    p.patent_title,
    COALESCE(cit.nb, 0)                                 AS nb_citations_recues,
    COALESCE(cpc.nb, 0)                                 AS nb_sous_classes_cpc
FROM dbo.patent AS p
JOIN pa             ON pa.patent_id  = p.patent_id
LEFT JOIN cit       ON cit.patent_id = p.patent_id
LEFT JOIN cpc       ON cpc.patent_id = p.patent_id;
GO

/* ---------- Évaluation interne SIMULÉE : normalisation des identifiants ----------
   Défauts réalistes corrigés : espaces, minuscules, séparateurs de milliers (virgules),
   préfixe « US ». Les identifiants restent comparables à dbo.patent.patent_id. */
CREATE OR ALTER VIEW interne.v_evaluation_normalisee AS
SELECT
    e.patent_id AS patent_id_brut,
    n.patent_id_norm,
    e.score_evaluation_simule,
    e.categorie_simulee,
    e.date_revue_simulee
FROM interne.evaluation_interne_SIMULEE AS e
CROSS APPLY (
    SELECT UPPER(REPLACE(REPLACE(LTRIM(RTRIM(e.patent_id)), ',', ''), ' ', '')) AS x
) AS s
CROSS APPLY (
    SELECT CASE WHEN LEFT(s.x, 2) = 'US' THEN SUBSTRING(s.x, 3, 30) ELSE s.x END AS patent_id_norm
) AS n;
GO

/* ---------- Dimension d'évaluation SIMULÉE ----------
   - uniquement des brevets présents dans les données publiques (jointure interne) ;
   - score valide (1 à 5) ;
   - doublons : on garde la revue la plus récente par brevet => relation 1-1 avec bi.fact_patent.
   Les lignes écartées sont comptées dans 03_quality_checks.sql (rien n'est caché). */
CREATE OR ALTER VIEW bi.dim_evaluation_simulee AS
WITH r AS (
    SELECT
        patent_id_norm,
        score_evaluation_simule,
        categorie_simulee,
        date_revue_simulee,
        ROW_NUMBER() OVER (
            PARTITION BY patent_id_norm
            ORDER BY date_revue_simulee DESC, score_evaluation_simule DESC
        ) AS rn
    FROM interne.v_evaluation_normalisee
    WHERE score_evaluation_simule BETWEEN 1 AND 5
)
SELECT
    r.patent_id_norm          AS patent_id,
    r.score_evaluation_simule AS score_evaluation_simule,
    r.categorie_simulee       AS categorie_simulee,
    r.date_revue_simulee      AS date_revue_simulee,
    N'SIMULÉ'                 AS source_donnee
FROM r
JOIN dbo.patent AS p ON p.patent_id = r.patent_id_norm
WHERE r.rn = 1;
GO

PRINT N'Vues du schéma bi créées.';
