SET NOCOUNT ON;
USE patent_demo;
DROP TABLE IF EXISTS #f;
SELECT p.patent_id, p.entreprise, d.annee, p.nb_citations_recues AS cit,
       e.score_evaluation_simule AS score, e.categorie_simulee AS cat,
       REPLACE(REPLACE(p.patent_title, CHAR(9), ' '), CHAR(10), ' ') AS titre
INTO #f
FROM bi.fact_patent p JOIN bi.dim_date d ON d.date_key = p.date_key
LEFT JOIN bi.dim_evaluation_simulee e ON e.patent_id = p.patent_id;
SELECT 'patent_id'+CHAR(9)+'entreprise'+CHAR(9)+'annee'+CHAR(9)+'cit'+CHAR(9)+'score'+CHAR(9)+'cat'+CHAR(9)+'titre';
SELECT patent_id,entreprise,annee,cit,ISNULL(CAST(score AS varchar(5)),''),ISNULL(cat,''),titre FROM #f;
