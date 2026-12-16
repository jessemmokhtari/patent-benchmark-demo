# Déroulé de la démo – 5 minutes

Chiffres : tous « dans cet échantillon public » (brevets américains `utility`, accordés 2015–2024, PatentsView / USPTO).
À dire dès le début : **données publiques uniquement, aucune donnée NXP, l'évaluation est simulée et étiquetée comme telle.**
Les chiffres ci-dessous viennent de SQL Server ; relis-les avant l'entretien et vérifie qu'ils s'affichent pareil dans ton `.pbix`.

| Minutage | Partie | À l'écran |
|---|---|---|
| 0:00 – 0:30 | 1. Contexte | page 1 du rapport |
| 0:30 – 1:30 | 2. Sources et croisement avec l'évaluation simulée | schéma de la chaîne (README), rapport qualité |
| 1:30 – 2:30 | 3. Modèle et DAX | vue Modèle, une mesure DAX |
| 2:30 – 4:00 | 4. Tableau de bord | pages 1, 3 et 4 |
| 4:00 – 4:30 | 5. Avant / après Tableau | captures côte à côte |
| 4:30 – 5:00 | 6. Limites | page 4 puis README |

## 1. Contexte (30 s)

« J'ai voulu reproduire, à petite échelle, la chaîne décrite dans l'offre : préparer des données depuis SQL Server,
les croiser avec des indicateurs externes, construire un modèle Power BI, et vérifier la qualité.
Je l'ai fait sur des données publiques : les brevets américains d'Infineon, STMicroelectronics, Texas Instruments et NXP, de 2015 à 2024.
Tout ce que je vais montrer est vrai pour cet échantillon public, pas pour NXP en interne. »

## 2. Sources et croisement avec l'évaluation simulée (1 min)

- Source : fichiers PatentsView (USPTO). Quatre tables : brevets, déposants, classifications CPC, citations. **Pas de pandas** : un script Python standard filtre et nettoie.
- Nettoyage clé : **harmoniser les noms des déposants.** J'ai trouvé 194 variantes de noms ; une table de correspondance explicite et versionnée en retient 137 et en exclut 57 (faux positifs comme « TI Automotive » qui n'a rien à voir avec Texas Instruments).
- Résultat : **28 965 brevets** ; Texas Instruments 9 331, Infineon 7 555, STMicroelectronics 6 917, NXP 5 162.
- Chargement dans SQL Server avec `BULK INSERT`, vues en étoile dans un schéma `bi`.
- **Croisement :** une table `evaluation_interne_SIMULEE`, dans un schéma séparé, générée avec une graine fixe, avec des défauts volontaires
  (692 identifiants mal formatés, 519 doublons, 346 brevets absents des données publiques).
  Les contrôles qualité retrouvent exactement ces nombres : **98,04 % des identifiants évalués correspondent**, et **59,68 % des brevets publics sont évalués**.

> Phrase de sécurité : « Cette évaluation est entièrement simulée : elle sert à montrer la méthode de croisement et de contrôle, pas à décrire un vrai portefeuille. »

## 3. Modèle et DAX (1 min)

- **Modèle en étoile** : un fait « brevet » (une ligne par brevet), des dimensions date, entreprise, CPC, et l'évaluation simulée.
- **Table de liaison** pour les CPC : un brevet a plusieurs sous-classes, donc sans elle on compte plusieurs fois le même brevet.
- **Un seul filtre bidirectionnel utile** (brevets ↔ liaison CPC) ; le un-à-un avec l'évaluation est bidirectionnel de force.
- **Table de dates marquée**, « Date/heure automatique » désactivée.
- Une mesure à montrer : *Part du déposant %* = `DIVIDE([Nb brevets], CALCULATE([Nb brevets], ALL(dim_assignee)))`.
  « Le dénominateur retire seulement le filtre entreprise, donc la part se recalcule selon l'année choisie. »
- **Chaque mesure est vérifiée par une requête SQL équivalente** (`sql/04_dax_verification.sql`) : mêmes chiffres des deux côtés.

## 4. Tableau de bord (1 min 30)

1. **Page 1, vue d'ensemble (30 s)** : 28 965 brevets, la répartition par entreprise, la sélection d'année.
2. **Page 3, évolution (30 s)** : « Je montre la tendance, mais avec deux réserves écrites sur la page. Les citations des années récentes sont mécaniquement sous-évaluées.
   Et la série NXP est discontinue avant 2017 dans ces données : le saut de 2016 à 2017 est une rupture de données, pas une croissance. »
3. **Page 4, évaluation SIMULÉE × citations (30 s)** : bandeau « simulé » visible. Le tableau des brevets « à abandonner » mais très cités :
   **33 brevets** dans l'échantillon. « C'est un exemple d'aide à la décision : le monde extérieur cite beaucoup un brevet que l'évaluation voudrait abandonner. »

## 5. Avant / après Tableau (30 s) – à adapter après ta mini-migration

- Montrer la capture Tableau et la page Power BI équivalente.
- « J'ai migré deux visuels avec un champ calculé. Ma méthode : comprendre l'usage, reconstruire le modèle et le DAX, puis comparer les chiffres avant validation. »
- Donner **ton** résultat réel de comparaison (identique, ou l'écart trouvé et sa cause) : **à compléter avec tes résultats, voir `tableau_to_powerbi_migration.md` §6.**
  Piège que tu as repéré : compter les lignes après une jointure double les brevets ; `COUNTD` ou une relation évite le double comptage.

## 6. Limites (30 s)

« Trois limites. Brevets américains uniquement ; pas d'évaluation interne réelle ni de coûts ; données arrêtées fin 2024.
Et deux précautions de lecture : la série NXP est discontinue avant 2017, et les citations dépendent de l'ancienneté du brevet. »

## Questions probables

- **Pourquoi des vues SQL plutôt que tout dans Power Query ?** Pour que chaque chiffre du rapport se vérifie avec une requête SQL, et que la logique métier soit à un seul endroit.
- **Pourquoi une table de liaison pour les CPC ?** Un brevet a plusieurs sous-classes ; sans liaison, un comptage par domaine répète les brevets. Le total par domaine dépasse donc le nombre de brevets, et c'est attendu (40 257 contre 28 965).
- **Pourquoi la relation bidirectionnelle ?** Pour qu'un filtre sur un domaine CPC réduise les brevets. C'est la seule exception, documentée.
- **Qu'est-ce qui était imparfait dans les données ?** Les noms de déposants (variantes, faux positifs), la rupture NXP avant 2017, les citations récentes, 23 % d'auto-citations. Tout est dans `docs/data_quality_report.md`.
- **Une erreur que tu as trouvée dans tes propres contrôles ?** Le contrôle des identifiants mal formatés comptait 587 au lieu de 692 : SQL Server ignore les espaces de fin dans une comparaison de chaînes. Corrigé avec une comparaison de longueurs.
- **Et Databricks ?** Ne pas dire « je l'ai essayé » si ce n'est pas fait. Dire : « je ne l'ai pas utilisé dans cette démo ; la logique SQL se transpose. »
- **Que ferais-tu avec des données internes réelles ?** Même méthode : table d'atterrissage sans contraintes, contrôle du taux de correspondance des identifiants, traitement des doublons, et mesures vérifiées en SQL.

## Plan B

Si le fichier `.pbix` ne s'ouvre pas : le PDF des 4 pages (voir README, section « Livrables à produire à la main ») et les captures Tableau avant/après.

Si le PDF Power BI n'existe pas encore, utiliser la **maquette de rendu** (`docs/mockup/maquette_page1.png` à `4.png`) et le dire d'emblée :
« Voici une maquette de rendu générée depuis la même base SQL Server, pas une capture de Power BI. Je peux ouvrir le modèle et les mesures en direct. »
Ne jamais la présenter comme une capture d'écran Power BI.

## Envoi après l'entretien

Pour un envoi par mail, joindre les 4 PNG de `docs/mockup/` en les nommant « maquettes », et rappeler les limites : brevets américains, évaluation simulée, pas de coûts.
Les chiffres de la maquette sont ceux de la section « Sources » ci-dessus (28 965 brevets, 98,04 %, 59,68 %, 33 brevets « à abandonner » très cités).
