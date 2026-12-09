# RoadSafety_Integration — BO1 + BO2 + BO3 + BO4 dans un seul projet Power BI

Ouvrir **`RoadSafety_Integration.pbip`** (un seul rapport, un seul modèle sémantique).

## Pages (menu latéral)
| Module | Pages |
|---|---|
| BO1 · When, conditions & who | BO1 · Module (accueil), 1 Overview & headlines, 2 When, 3 Conditions, 4 Who |
| BO2 · Dangerous regions | BO2 · Module (accueil), 1 Where, 2 Deprivation, 3 Risk score, 4 Urban vs rural, 5 Neighbourhoods, 6 Hotspots (DBSCAN) |
| BO3 · Anticipate risk | 1 Overview, 2 Severity trends, 3 Trends & drivers, 4 Forecast, 5 Year-over-year |
| BO4 · Drivers & vehicles | 1 Driver profile, 2 Vehicle profile, 3 Severity & hotspots, 4 Manoeuvre & impact, 5 High-risk combinations |
| BO5 · Police response | BO5 · Module (accueil), 1 Overview, 2 Where, 3 When & which |

## Étapes pour que tout fonctionne
1. **Base SQL** : `DW_RoadSafety` doit contenir les tables du DW (ETL) + `Forecast_Monthly` (BO3) + `ML_BO4_Rules` (BO4) + `ML_BO2_Hotspots` / `ML_BO2_Hotspot_Points` (BO2).
   La base de staging (paramètre `StagingDatabase`, par défaut `SA_RoadSafety` ; elle s'appelait `UKRS_SA` sur la machine d'origine de BO2), table `dbo.Ref_Codes`, sert à BO2 pour le nom des autorités locales. L'ETL (ETL-MASTER) ne crée pas cette table : voir l'étape 2c. Elle n'est plus nécessaire pour les noms : la liste des 421 autorités locales est maintenant intégrée au modèle (requête `Ref_LocalAuthority`).
2. **Tables ML de BO1** (une seule fois) : double-cliquer `sources/BO1_ml/SETUP_ML_TABLES.bat`
   (crée `ML_BO1_Network_Archetype`, `ML_BO1_Crash_Scenario`, `ML_BO1_Model_Summary` dans `DW_RoadSafety`).
2b. **Hotspots DBSCAN de BO2** (une seule fois) : double-cliquer `sources/BO2_ml/run_dbscan.bat` (modifier `SERVER` si besoin).
2c. **(Obsolète) Noms des autorités locales** : plus nécessaire, voir ci-dessus. Ancienne méthode, facultative : télécharger le « Open dataset data guide » (.xlsx) sur https://www.gov.uk/government/statistical-data-sets/road-safety-open-data, le placer dans `sources/BO2_ml/`, puis double-cliquer `sources/BO2_ml/load_ref_codes.bat`. Le script crée `SA_RoadSafety.dbo.Ref_Codes`.
   Crée `ML_BO2_Hotspots` et `ML_BO2_Hotspot_Points` dans `DW_RoadSafety`.
3. **Serveur SQL** : un paramètre **`ServerName`** (défaut `localhost`) remplace l'ancien `SELIM` codé en dur dans toutes les tables.
   Pour changer : Power BI Desktop → *Transformer les données → Modifier les paramètres* → mettre le nom du serveur (ex. `SELIM`, `.\SQLEXPRESS`).
4. Ouvrir le `.pbip` → **Actualiser**.

## Ce qui a été fait dans le modèle
- Ajout de 5 tables : `Dim_Casualty`, `Dim_Position`, `ML_BO1_Network_Archetype`, `ML_BO1_Crash_Scenario`, `ML_BO1_Model_Summary` + 5 relations.
- Les 76 mesures de BO1 sont dans `Fact_Collision` / `Fact_Casualty` (dossier d'affichage **BO1**).
- BO1 décodait les codes (jour, mois, météo, force de police…) dans Power Query ; BO3/BO4 les décodent en DAX. Pour ne rien casser, les colonnes d'origine sont **inchangées** et les versions décodées de BO1 sont des colonnes DAX en plus :
  `Dim_Date[month_name_full, day_name_full, day_ordered]`, `Dim_Time[time_band_full]`, `Dim_Conditions[*_desc]`,
  `Dim_Location[police_force_desc, urban_or_rural_desc, Country]`, `Dim_Severity[injury_based_label]`.
- 4 mesures BO1 avaient le même nom que des mesures BO3/BO4 avec une définition différente → renommées `BO1 Fatalities`, `BO1 Adjusted KSI`, `BO1 KSI Previous Year`, `BO1 KSI YoY %` (les noms affichés dans les visuels sont restés identiques).
- Le filtre global BO1 (année 2020–2024) est devenu un **filtre de page** sur les 4 pages BO1, pour ne pas modifier BO3/BO4.

## Ce qui a été ajouté pour BO2
- 3 tables : `ML_BO2_Hotspots`, `ML_BO2_Hotspot_Points`, `Min Hotspot KSI` (paramètre du curseur) + 3 relations (`Hotspot_Points` → `Hotspots`, `Dim_Location`, `Dim_Time`).
- 2 requêtes Power Query masquées `Ref_Codes` et `Ref_LocalAuthority` (base donnée par le paramètre `StagingDatabase`) fusionnées dans `Dim_Location` pour créer `local_authority_name`.
- Colonnes ajoutées (rien d'existant n'est modifié) : `Dim_Location[local_authority_name, urban_rural, Neighbourhood]` + hiérarchie `country Hierarchy`, `Dim_Casualty[Deprivation group]`
  (calculé sur les libellés décodés de BO1 : « Most deprived 10% », etc.).
- 12 mesures BO2 dans `Fact_Collision` (dossier d'affichage **BO2**) + 6 mesures « Hotspot » dans `ML_BO2_Hotspot_Points`.
  `Casualties`, `Fatalities`, `Adjusted KSI`, `Collisions` existaient déjà (BO3) avec la même définition : réutilisées telles quelles.
- Conflit de nom : BO4 a déjà une mesure `Severity Rate` (définition différente) → celles de BO2 sont `BO2 Severity Rate`, `BO2 National Severity Rate`, `BO2 Risk Flag`, `BO2 Risk Color` (les titres affichés restent « Severity Rate », « vs national »).
- Comme pour BO1, un **filtre de page 2020–2024** est appliqué sur les 6 pages BO2.

## Pages BO2
Les 6 pages (1920×1080 à l'origine) ont été remises à l'échelle 1480×720 avec le même bandeau, la même barre latérale (boutons `›` vers les 6 pages) et le même fond que BO1/BO3/BO4. Le segment *Year* de BO2 est indépendant de celui de BO3/BO4.

## Pages BO1
Les pages BO1 (1920×1080) ont été remises à l'échelle 1480×720 avec le même bandeau, la même barre latérale et le même fond que BO3/BO4 ; les segments (slicers) sont dans la rangée sous le titre. La barre de navigation interne de BO1 est remplacée par les boutons `›` du menu latéral.

## Dossier `sources/`
`BO1_ml` (SQL, CSV ML, notebook, scripts, chargement), `BO1_docs`, `BO2_ml` (DBSCAN), `BO2_docs` (CRISP-DM, choix de visuels, guide d'intégration d'origine), `BO3`, `BO4_ml`, `BO4_docs` : scripts Python/SQL de chaque module.

## Corrections BO2 (après premier test)
- Page Deprivation : les 2 graphiques utilisaient « Deprivation group » comme groupe Power BI ; ils pointent maintenant vers la colonne calculée `Dim_Casualty[Deprivation group]`.
- Page Hotspots : « Min Hotspot KSI » redevient un paramètre numérique (curseur à valeur unique, défaut 5).
- Page Risk score : la matrice démarre au niveau pays (région > force de police > autorité locale, avec les boutons d'exploration).
- Les cartes nécessitent l'option Power BI : Fichier > Options > Global > Sécurité > « Utiliser les visuels Carte et Carte choroplèthe ».

## Ce qui a été ajouté pour BO5
BO5 n'utilise que les tables déjà présentes (`Fact_Collision`, `Dim_Date`, `Dim_Time`, `Dim_Location`, `Dim_Severity`, `Dim_Conditions`, `Dim_Road`) : rien à créer dans `DW_RoadSafety`, aucune requête nouvelle vers SQL Server.
- 4 tables, toutes préfixées `BO5` :
  - `BO5 Measures` : les 35 mesures BO5 (dossiers d'affichage 1 Counts … 9 Map). `Collisions` existait déjà (BO3), la mesure BO5 s'appelle donc `BO5 Collisions`.
  - `BO5 Police Force` : les 44 forces de police avec leur contour pour la carte (liste intégrée, sans base de données).
  - `BO5 Weekday` (jours Lun → Dim) et `BO5 Trend Year` (années des courbes) : tables calculées DAX.
- 2 relations : `Dim_Location[police_force]` → `BO5 Police Force[police_force_code]` et `Dim_Date[day_of_week]` → `BO5 Weekday[day_of_week]`. Aucune colonne ni mesure existante n'est modifiée.
- 3 pages `BO5 · 1 Overview`, `BO5 · 2 Where`, `BO5 · 3 When & which` (1480×720, même bandeau, même barre latérale, même fond). Les segments BO5 sont synchronisés entre eux seulement (groupes `bo5_*`).
- Page `BO5 · Module` : la note « Module planned » est remplacée par les 3 boutons de pages, et le texte STATUS décrit le module.
- Taux de présence = collisions où un policier est venu ÷ collisions signalées sur place. Un `police_attended` vide (collision auto-déclarée) est exclu du taux. Avec un DW chargé par le `DW_Load.dtsx` d'origine, les auto-déclarées valent 0 (non présentes) : le taux est alors d'environ 69 % chaque année et le texte de synthèse le signale.
- Source BO5 et script d'intégration (relançable) : dépôt `BO5_Police_Response`, `python tools/build_pbip.py` puis `python tools/integrate_bo5.py <dossier integration>`.