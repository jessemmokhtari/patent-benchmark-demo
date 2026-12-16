/* =====================================================================
   Étape 3 – Création de la base et des tables
   Base : patent_demo (SQL Server 2022 Express, instance SQLEXPRESS)
   Schémas :
     dbo      données publiques USPTO (PatentsView), nettoyées par 02_filter_clean.py
     stg      zone d'atterrissage (staging) : colonnes identiques aux CSV
     interne  évaluation interne SIMULÉE (jamais mélangée aux données publiques)
     bi       vues du modèle en étoile pour Power BI (créées par 02_views_star_schema.sql)
   Ce script est rejouable : il supprime puis recrée les tables.
   Fichier encodé en UTF-8 avec BOM : à ouvrir en UTF-8 dans SSMS.
   Données publiques USPTO uniquement. Les données SIMULÉES sont isolées dans le schéma interne.
   ===================================================================== */

USE master;
GO
IF DB_ID(N'patent_demo') IS NULL
    CREATE DATABASE patent_demo;
GO
USE patent_demo;
GO

IF SCHEMA_ID(N'stg')     IS NULL EXEC(N'CREATE SCHEMA stg');
IF SCHEMA_ID(N'interne') IS NULL EXEC(N'CREATE SCHEMA interne');
IF SCHEMA_ID(N'bi')      IS NULL EXEC(N'CREATE SCHEMA bi');
GO

/* ---------- Nettoyage (ordre inverse des dépendances) ---------- */
DROP TABLE IF EXISTS dbo.citation;
DROP TABLE IF EXISTS dbo.patent_cpc;
DROP TABLE IF EXISTS dbo.patent_assignee;
DROP TABLE IF EXISTS dbo.assignee;
DROP TABLE IF EXISTS dbo.patent;
DROP TABLE IF EXISTS stg.patent_assignee;
DROP TABLE IF EXISTS interne.evaluation_interne_SIMULEE;
GO

/* ---------- Données publiques ---------- */

-- Un brevet américain accordé (utility, non retiré, 2015-2024).
-- patent_id est du TEXTE : il peut contenir des lettres (D..., PP..., RE...).
CREATE TABLE dbo.patent (
    patent_id     varchar(20)    NOT NULL CONSTRAINT PK_patent PRIMARY KEY,
    patent_type   varchar(20)    NOT NULL,
    patent_date   date           NOT NULL,   -- date d'octroi
    patent_title  nvarchar(1000) NULL
);

-- Variante de nom de déposant retenue (59 lignes) et son nom canonique (4 entreprises).
CREATE TABLE dbo.assignee (
    assignee_id     varchar(36)   NOT NULL CONSTRAINT PK_assignee PRIMARY KEY,
    raw_name        nvarchar(256) NOT NULL,
    canonical_name  varchar(50)   NOT NULL   -- NXP | Infineon | STMicroelectronics | Texas Instruments
);

-- Lien brevet - déposant (plusieurs déposants possibles par brevet).
CREATE TABLE dbo.patent_assignee (
    patent_id          varchar(20) NOT NULL CONSTRAINT FK_pa_patent   FOREIGN KEY REFERENCES dbo.patent(patent_id),
    assignee_id        varchar(36) NOT NULL CONSTRAINT FK_pa_assignee FOREIGN KEY REFERENCES dbo.assignee(assignee_id),
    assignee_sequence  int         NOT NULL,
    CONSTRAINT PK_patent_assignee PRIMARY KEY (patent_id, assignee_id)
);

-- Classification CPC au niveau sous-classe (ex. H01L). Un brevet a plusieurs sous-classes.
CREATE TABLE dbo.patent_cpc (
    patent_id        varchar(20) NOT NULL CONSTRAINT FK_cpc_patent FOREIGN KEY REFERENCES dbo.patent(patent_id),
    cpc_section      varchar(10) NOT NULL,   -- ex. H
    cpc_class        varchar(20) NOT NULL,   -- ex. H01
    cpc_subclass     varchar(20) NOT NULL,   -- ex. H01L
    has_inventional  bit         NOT NULL,   -- 1 si au moins un code « inventional »
    CONSTRAINT PK_patent_cpc PRIMARY KEY (patent_id, cpc_subclass)
);

-- Citations REÇUES : citing_patent_id cite cited_patent_id (un de nos brevets).
-- Pas de clé étrangère sur le brevet qui cite : il peut être n'importe quel brevet américain.
CREATE TABLE dbo.citation (
    citing_patent_id  varchar(20) NOT NULL,
    cited_patent_id   varchar(20) NOT NULL CONSTRAINT FK_cit_cited FOREIGN KEY REFERENCES dbo.patent(patent_id),
    CONSTRAINT PK_citation PRIMARY KEY (cited_patent_id, citing_patent_id)
);

/* ---------- Staging : même structure que patent_assignee.csv (5 colonnes) ---------- */
CREATE TABLE stg.patent_assignee (
    patent_id          varchar(20)   NOT NULL,
    assignee_id        varchar(36)   NOT NULL,
    assignee_sequence  int           NOT NULL,
    raw_name           nvarchar(256) NOT NULL,
    canonical_name     varchar(50)   NOT NULL
);

/* ---------- Évaluation interne SIMULÉE ----------
   Table d'atterrissage VOLONTAIREMENT sans contraintes : elle contient des défauts réalistes
   (doublons, identifiants mal formatés, brevets absents des données publiques),
   traités ensuite dans la vue bi.dim_evaluation_simulee et mesurés par 03_quality_checks.sql.
   DONNÉES SIMULÉES : démonstration de la méthode de croisement, jamais une évaluation réelle. */
CREATE TABLE interne.evaluation_interne_SIMULEE (
    patent_id                varchar(30)  NULL,   -- brut : peut être mal formaté
    score_evaluation_simule  int          NULL,   -- attendu : 1 à 5
    categorie_simulee        nvarchar(30) NULL,   -- stratégique | à surveiller | à abandonner
    date_revue_simulee       date         NULL
);
GO

PRINT N'Tables créées dans patent_demo.';
