# Rapport qualité des données

Démo – benchmark de brevets (données publiques USPTO). Chiffres « dans cet échantillon public » :
brevets américains `utility` accordés du 01/01/2015 au 31/12/2024 (PatentsView, release du 31/12/2024),
4 entreprises comparées. Aucune donnée interne NXP.

Les contrôles sont rejouables : [sql/03_quality_checks.sql](../sql/03_quality_checks.sql)
(sortie du dernier passage : `data/quality_checks_output.txt`).

> **Partie B : données SIMULÉES.** L'évaluation interne est générée par `scripts/04_simulate_internal_eval.py`
> (graine fixe). Elle sert à démontrer la méthode de croisement, jamais à décrire une vraie évaluation.

## 1. Synthèse

| Zone | Résultat |
|---|---|
| Chargement fichiers → SQL Server | 6 tables sur 6 : lignes SQL = lignes CSV |
| Contrôles sur les données publiques (partie A) | 17 contrôles chiffrés avec valeur attendue : tous OK |
| Croisement avec l'évaluation SIMULÉE (partie B) | 98,04 % des identifiants évalués retrouvés ; 59,68 % des brevets publics évalués |
| Limite principale | série NXP discontinue avant 2017 (voir §3) |

## 2. Problèmes trouvés et corrections

### Données publiques

| Problème | Mesure | Correction |
|---|---|---|
| Plusieurs noms pour une même entreprise | 194 variantes de noms candidates trouvées | table de correspondance explicite et versionnée ([data/reference/assignee_name_mapping.csv](../data/reference/assignee_name_mapping.csv)) : 137 variantes retenues, 57 exclues |
| Faux positifs sur le nom | ex. Inxpect, InXpo, famille « TI Group / TI Automotive » (sans lien avec Texas Instruments) | exclus, avec la raison notée pour chaque ligne |
| Sociétés distinctes proches | Qimonda (scindée d'Infineon), Datang NXP (coentreprise), Burr-Brown (filiale rachetée) | exclus par prudence ; Burr-Brown (~200 brevets) est un choix réversible |
| Brevets hors périmètre | 42 244 hors 2015–2024, 254 hors type `utility`, 106 retirés | filtrés ; 0 date invalide, 0 doublon de `patent_id` |
| Plusieurs variantes de nom sur un même brevet | 29 774 liens brevet–déposant pour 28 965 brevets | un brevet n'est compté qu'une fois par entreprise (`DISTINCT` dans `bi.fact_patent`) |
| Un brevet sans classification CPC | 1 brevet | conservé, `nb_sous_classes_cpc = 0` |

Contrôles de cohérence sur SQL Server, tous à 0 anomalie : brevets sans déposant, titres vides, dates hors période ou futures,
dates absentes de `dim_date`, doublons de `patent_id` dans le fait, brevets rattachés à plusieurs entreprises du benchmark,
citations dont le brevet cité est absent, brevets qui se citent eux-mêmes.

Répartition obtenue : Texas Instruments 9 331, Infineon 7 555, STMicroelectronics 6 917, NXP 5 162 brevets (total 28 965).
Les comptes SQL et les comptes du filtrage Python sont identiques.

### Croisement avec l'évaluation SIMULÉE

Défauts injectés volontairement, puis détectés par les contrôles SQL (les nombres coïncident avec la simulation) :

| Contrôle (SIMULÉ) | Valeur | Traitement |
|---|---|---|
| Lignes brutes | 18 152 | table d'atterrissage sans contraintes (`interne.evaluation_interne_SIMULEE`) |
| Identifiants mal formatés (espaces, casse, virgules, préfixe `US`) | 692 | normalisés dans la vue `interne.v_evaluation_normalisee` |
| Doublons d'évaluation | 519 | on garde la revue la plus récente par brevet (relation 1-1 avec le fait) |
| Brevets évalués introuvables dans les données publiques | 346 | exclus de `bi.dim_evaluation_simulee`, mais comptés |
| Brevets publics sans évaluation | 11 678 | restent dans le fait, évaluation vide |
| Scores hors 1–5, catégories hors liste, dates invalides | 0 | – |

- **Taux de correspondance des identifiants évalués** : 98,04 % (17 287 retrouvés sur 17 633 distincts).
- **Taux de brevets publics évalués** : 59,68 % (cette mesure alimente la mesure DAX « Taux de brevets évalués % »).

**Erreur trouvée dans nos propres contrôles.** Le premier passage comptait 587 identifiants mal formatés au lieu de 692.
Cause : SQL Server ignore les espaces de fin dans une comparaison de chaînes, donc `'10002089 '` était jugé égal à `'10002089'`.
Le contrôle B02 compare maintenant les longueurs (`DATALENGTH`) et utilise une collation binaire. La normalisation elle-même était correcte.

## 3. Ce qui reste imparfait

- **Série NXP discontinue avant 2017.** « NXP USA, Inc. » (ex-Freescale) n'apparaît qu'à partir de 2016 dans ce jeu de données
  (10 brevets en 2016, 599 en 2017). Les brevets Freescale accordés en 2015–2016 ne sont rattachés à aucun nom retenu.
  Le saut de 301 brevets en 2016 à 895 en 2017 reflète cette rupture, pas une croissance du portefeuille. Cause non investiguée.
- **Citations reçues dépendantes de l'ancienneté.** Un brevet de 2015 a eu neuf ans pour être cité, un brevet de 2024 quelques mois :
  les citations moyennes des années récentes sont sous-estimées.
- **Auto-citations comptées.** 9 223 des 40 634 citations (23 %) lient deux brevets de la même entreprise. Elles ne sont pas retirées.
- **Désambiguïsation des déposants non vérifiée au-delà des noms.** Nous nous appuyons sur le regroupement PatentsView et sur nos règles de nom ;
  quelques noms mêlent la société et un tiers (4 brevets) et sont classés dans l'entreprise concernée.
- **Évaluation SIMULÉE.** Les défauts sont ceux que nous avons choisi d'injecter : le rapport montre que la méthode de contrôle les détecte,
  pas que des données internes réelles auraient les mêmes défauts.
- **Périmètre.** Brevets américains uniquement, arrêtés au 31/12/2024, sans coûts.
