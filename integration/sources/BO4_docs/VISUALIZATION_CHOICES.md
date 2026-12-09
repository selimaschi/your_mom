# BO4 – Justification des choix de visualisation
**Projet** : UK Road Safety – blackberry analytics · **Responsable BO4** : Selim Aschi
**Objectif BO4** : identifier les conducteurs et les véhicules les plus impliqués dans les accidents graves, afin que les autorités adaptent permis et campagnes, et que les assureurs tarifent le risque.
**Source** : `Fact_Vehicle` (grain : un véhicule dans une collision) + Dim_Vehicle, Dim_Driver, Dim_Manoeuvre, Dim_Impact, Dim_Location, Dim_Time, Dim_Date, Dim_Severity.

![Carte de choix des graphiques](chart_choice_map.png)

## 1. Règles transversales
| Règle | Application |
|---|---|
| Le **titre est une légende** (ce que l'on mesure et par quoi), jamais une question ni une conclusion | « Severity rate by driver age group » et non « How severe, by driver age group? » |
| La **conclusion apparaît au survol** et dépend des filtres | Pages d'infobulle `tt_profile` et `tt_urbanrural` (mesures `Tooltip Title`, `Tooltip Conclusion`…) |
| Les **textes de synthèse sont dynamiques** | Une carte par page (`Narrative …`) recalculée à chaque filtre ; plus aucun chiffre écrit en dur |
| **Code couleur sémantique** | Bleu = volume · Rouge = gravité · Violet = déclencheur / risque relatif · Gris = sous le seuil |
| **Un en-tête différent par page** | Chaque page a ses propres segments (slicers) et KPI, selon sa fonction (voir §2) |
| **Petits échantillons protégés** | Matrice : cellules < 30 véhicules masquées ; synthèses : minimum 100 véhicules |
| **Gravité = KSI** | Severity rate = véhicules impliqués dans une collision mortelle ou grave ÷ tous les véhicules |

## 2. En-têtes par page (segments + KPI)
| Page | Fonction | Segments | KPI |
|---|---|---|---|
| 1 Driver Profile | Qui conduit | Year, Area type, Vehicle group | Vehicles involved, Avg driver age, Drivers 16-25, Drivers 66+, Male drivers |
| 2 Vehicle Profile | Quels véhicules | Year, Area type, Driver age group | Avg vehicle age, Cars, Motorcycles, Bicycles, Vehicles 11+ years |
| 3 Severity & Risk Hotspots | Quelles combinaisons sont à risque | Year, Area type, **Risk threshold (déclencheur)** | KSI vehicles, Fatal vehicles, Severity rate, KSI vs prior year, **Profiles above threshold** |
| 4 Manoeuvre, Impact & Combinations | Comment l'accident survient | Year, **Risk threshold**, Time of day | Urban severity, Rural severity, Rural minus urban, Fatal rate, Skidding / overturning |
| 5 High-risk Combinations (Apriori) | Quelles combinaisons conducteur + véhicule sont liées aux accidents graves (ML) | **Lift threshold (déclencheur)**, Vehicle group, Driver age group, Area type | Rules above threshold, Highest lift, Highest severity rate, Overall severity rate |

Area type est volontairement absent de la page 4 : les graphiques comparent déjà urbain et rural.

## 3. Justification visuel par visuel
### Page 1 – Driver Profile
| Visuel | Type | Pourquoi ce choix |
|---|---|---|
| Vehicles by driver age group | Histogramme (colonnes) | Catégories **ordonnées** (tranches d'âge) : l'axe horizontal garde l'ordre naturel et montre la forme de la distribution. Bleu = volume. |
| Severity rate by driver age group | Histogramme (colonnes) | Même axe que le précédent pour comparer volume et gravité tranche par tranche ; rouge = gravité. |
| Vehicle share by driver sex | **Anneau (donut)** | Relation **partie-du-tout** avec seulement 3 catégories (homme, femme, inconnu) dont la somme fait 100 %. Au-delà de 5 parts un donut devient illisible ; ici l'œil lit immédiatement la domination masculine. Étiquettes en % du total. |
| Severity rate by time of day | Colonnes | 5 plages horaires **ordonnées** dans le temps. |
| Severity rate by driver sex | Barres horizontales | Comparaison de 2 catégories par un taux ; barres alignées sur une base commune = comparaison de longueurs, la perception la plus précise. Complète le donut (volume) par la gravité. |
| Severity rate by trip purpose | Barres horizontales | Libellés longs (« Leisure / personal ») : lisibles à l'horizontale. |

### Page 2 – Vehicle Profile
| Visuel | Type | Pourquoi ce choix |
|---|---|---|
| Vehicles by vehicle type | Barres horizontales triées | ~20 catégories à libellés longs : classement ; barre de défilement. |
| Vehicles by vehicle group | Barres horizontales | 6 groupes ; vue agrégée de la précédente (niveau de lecture rapide). |
| Vehicles by vehicle age / Severity rate by vehicle age | Colonnes | Tranches d'âge du véhicule **ordonnées** ; volume (bleu) puis gravité (rouge) alignés. |
| Vehicles by first point of impact | Barres horizontales | 4-6 catégories nominales sans ordre : classement par volume. |

### Page 3 – Severity & Risk Hotspots
| Visuel | Type | Pourquoi ce choix |
|---|---|---|
| Severity rate by vehicle type | **Barres empilées à 2 séries** (au-dessus / sous le seuil) | Rend visible le **déclencheur** : une barre est rouge si son taux dépasse le seuil choisi, grise sinon. Les séries sont exclusives, donc la barre reste unique. |
| Severity rate by vehicle group and driver age group | **Matrice avec dégradé** | Croisement de 2 dimensions catégorielles (groupe de véhicule × tranche d'âge) + 1 mesure : la matrice colorée fait apparaître les « points chauds » (ex. moto 66-75). Cellules < 30 véhicules masquées. |
| Vehicles and severity rate by vehicle type | **Nuage de points / bulles** | Seul graphique adapté à la **relation entre 2 mesures** : fréquence (X) vs gravité (Y), taille = nb de graves. Montre que fréquence ≠ risque (voiture : très fréquente, peu grave ; moto : rare, très grave). |
| Severity rate by driver age group | Colonnes empilées (seuil) | Même déclencheur appliqué à l'âge. |

### Page 4 – Manoeuvre, Impact & Combinations
| Visuel | Type | Pourquoi ce choix |
|---|---|---|
| Severity rate by first point of impact | Colonnes empilées (seuil) | 4 points d'impact ; déclencheur. « No impact » et « Unknown » exclus (taux non représentatifs). |
| Severity rate by vehicle group: urban vs rural | Barres groupées (2 séries) | Comparaison **côte à côte de 2 séries** par catégorie ; révèle les combinaisons du type « moto + route rurale ». |
| Severity rate by driver age group: urban vs rural | Colonnes groupées (2 séries) | Idem pour l'âge ; étiquettes retirées pour la lisibilité (valeurs au survol). |
| Severity rate by skidding / overturning | Barres empilées (seuil) | 5-6 catégories nominales. |
| Severity rate by vehicle manoeuvre | Barres empilées (seuil) triées | ~16 manœuvres à libellés longs : classement horizontal. |

### Page 5 – High-risk Combinations (Apriori) — partie ML de BO4
Source : table `ML_BO4_Rules` écrite par `ml/bo4_apriori.py` (règles d'association *antécédent → gravité = KSI*). Cette page remplace le croisement « fait à la main » de la page 3 par de vraies combinaisons de 2 à 4 critères (âge, véhicule, zone, sexe, tranche horaire, manœuvre, lumière).

| Visuel | Type | Pourquoi ce choix |
|---|---|---|
| Lift by high-risk combination | Barres horizontales triées (violet) | Une règle = un libellé long (« Age: 21-25 + Area: Rural + Vehicle: Motorcycle ») : les barres horizontales laissent lire le libellé ; le tri par lift donne directement le classement. Violet = risque relatif (comme le Risk Index). |
| Association rules (tableau) | Tableau avec dégradé sur le lift | Le jury doit pouvoir **lire les valeurs exactes** de support, confiance et lift : seul le tableau le permet pour des règles nommées. |
| Support vs severity rate | Nuage de points / bulles | Relation entre **2 mesures** : fréquence de la règle (support) et sa gravité (confiance). Le coin haut-droite = combinaisons à la fois fréquentes et graves ; taille = nombre de véhicules KSI. |
| Rules above threshold by vehicle group | Colonnes | Quelle famille de véhicules apparaît le plus dans les règles à risque (classement de catégories nominales). |

**Déclencheur** : le segment *Lift threshold* (1,50x à 4,00x) filtre les règles affichées ; il met à jour le KPI *Rules above threshold*, le tableau, les graphiques et le texte dynamique (mesure `Narrative Rules`). Si aucune valeur n'est choisie, le seuil vaut 1,50x (seuil minimal de l'exploration).

**Lecture des mesures** : *support* = véhicules KSI avec la combinaison ÷ tous les véhicules ; *confiance* = taux de gravité de la combinaison (même définition que `Severity Rate`) ; *lift* = confiance ÷ taux de gravité global (même définition que `Risk Index`).

### Cartes (KPI, synthèses, insights)
Une **carte** est le bon visuel pour une valeur unique qui doit rester visible en permanence ; les KPI sont dans l'en-tête de page. Les textes dynamiques utilisent aussi une carte, car une zone de texte standard ne peut pas contenir de mesure DAX.

## 4. Déclencheurs BO4 : « Risk threshold » (pages 3-4) et « Lift threshold » (page 5)
- **Action** : l'utilisateur choisit un seuil de taux de gravité (10 % à 50 %) dans le segment *Risk threshold* (pages 3 et 4, synchronisé). Sans choix, le seuil = taux moyen global.
- **Ce qui se déclenche** :
  1. Les barres/colonnes passent en **rouge (au-dessus du seuil)** ou **gris (en dessous)** (mesures `Severity Above Threshold` / `Severity Within Threshold`).
  2. Le KPI **Profiles above threshold** compte les profils *groupe de véhicule × âge du conducteur* (≥ 30 véhicules) qui dépassent le seuil.
  3. Le texte dynamique indique « X profils sur Y dépassent le seuil » avec la recommandation (permis, campagnes, surprime assureur).
- **Lien avec BO4** : le seuil joue le rôle du critère de décision des autorités (quels profils réglementer) et des assureurs (quels profils surcharger).

## 5. Conclusions au survol
Deux pages d'infobulle masquées :
- `tt_profile` (tous les graphiques) : titre du point survolé, année/zone, véhicules, véhicules graves, taux de gravité, indice de risque (1,00 = moyenne), puis une **conclusion générée** : très haut risque (≥ 1,5), au-dessus de la moyenne (≥ 1,15), proche de la moyenne, en dessous ; échantillon < 30 signalé.
- `tt_urbanrural` (graphiques urbain/rural) : taux urbain, rural, écart et conclusion.
Les conclusions changent avec les filtres Year, Area type, et tous les segments de la page.
