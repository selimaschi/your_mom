# BO4 – CRISP-DM (texte pour la présentation)

**1. Business understanding.** Les autorités veulent adapter permis et campagnes de prévention, les assureurs veulent tarifer le risque : quels profils conducteur + véhicule sont le plus souvent impliqués dans une collision mortelle ou grave ? Critère de succès : des combinaisons nommées (par ex. « jeune conducteur + moto + route rurale ») avec leur taux de gravité.

**2. Data understanding.** Table de faits `Fact_Vehicle` (un véhicule par collision) reliée à `Dim_Driver`, `Dim_Vehicle`, `Dim_Location`, `Dim_Time`, `Dim_Manoeuvre`, `Dim_Conditions` et `Dim_Severity`. Les valeurs sont des codes STATS19 ; -1 signifie « inconnu », jamais zéro.

**3. Data preparation.** Décodage des codes (mêmes libellés que le modèle Power BI), regroupement des 20 types de véhicule en 6 groupes, âge en tranches, heure en 5 plages. Chaque attribut devient un *item* « attribut = valeur » ; les valeurs inconnues sont exclues. La gravité est la cible : KSI = codes 1 ou 2, comme dans le dashboard. Les données sont agrégées dans SQL Server avant d'arriver dans Python.

**4. Modeling.** Règles d'association (Apriori) *antécédent → gravité = KSI*, 4 critères au plus. Seuils : support ≥ 0,5 %, confiance ≥ 30 %, lift ≥ 1,5. On ne garde que les règles « productives » : une règle plus longue doit gagner au moins 2 points de confiance sur chacune de ses sous-règles.

**5. Evaluation.** Support (fréquence de la règle), confiance (= taux de gravité de la combinaison) et lift (= confiance ÷ taux de gravité global). Un lift de 2 signifie que la combinaison est deux fois plus souvent liée à un accident grave que l'ensemble des véhicules. Les règles sont des associations, pas des causes.

**6. Deployment.** Les règles sont réécrites dans l'entrepôt (`dbo.ML_BO4_Rules`, `DW_RoadSafety`) et affichées dans la page 5 de Power BI, avec un seuil de lift réglable (déclencheur), un texte dynamique et des recommandations pour les autorités et les assureurs.
