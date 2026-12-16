SET NOCOUNT ON;
USE patent_demo;
SELECT 'patent_id'+CHAR(9)+'cpc_subclass'+CHAR(9)+'section';
SELECT b.patent_id, b.cpc_subclass, c.cpc_section_libelle FROM bi.bridge_patent_cpc b JOIN bi.dim_cpc c ON c.cpc_subclass=b.cpc_subclass;
