# BO4 – Règles d'association (Apriori)

Partie **ML** de BO4 (*Drivers and vehicles*) : trouver les combinaisons conducteur + véhicule (+ contexte) liées aux accidents mortels ou graves.

## Lancer
```bash
uv sync                                        # crée .venv et installe les dépendances (pyproject.toml, à la racine)
uv run ml/bo4_apriori.py                       # authentification Windows, serveur SELIM
uv run ml/bo4_apriori.py --auth sql --user sa --password "***"
uv run ml/bo4_apriori.py --driver "ODBC Driver 18 for SQL Server"
```
Le script écrit `dbo.ML_BO4_Rules` dans `DW_RoadSafety` **et** `BO4_rules.csv` à côté. Ensuite : Power BI Desktop → Actualiser.

Sans accès à SQL Server : exécuter `export_sample.sql` dans SSMS, enregistrer en CSV, puis
`uv run ml/bo4_apriori.py --csv-in export.csv --no-sql`.

`--demo` génère des données **fictives** pour tester l'installation ; ses règles n'ont aucune valeur analytique.

## Définitions
| Terme | Définition |
|---|---|
| Transaction | un véhicule impliqué dans une collision (grain `Fact_Vehicle`) |
| KSI | `severity_code` 1 ou 2 (mortel ou grave), comme le dashboard |
| Items | tranche d'âge, groupe de véhicule, zone urbaine/rurale, sexe, tranche horaire, manœuvre, lumière (+ météo avec `--with-weather`) |
| Support | véhicules (combinaison ET KSI) ÷ tous les véhicules |
| Confiance | véhicules (combinaison ET KSI) ÷ véhicules (combinaison) = `Severity Rate` du dashboard |
| Lift | confiance ÷ taux de gravité global = `Risk Index` du dashboard |

## Paramètres (défauts)
`--min-support 0.005` · `--min-confidence 0.30` · `--min-lift 1.5` · `--max-len 4` · `--min-improvement 0.02`
(une règle plus longue n'est gardée que si elle gagne ≥ 2 points de confiance sur chacune de ses sous-règles ; `0` = tout garder).
Autres : `--year-from/--year-to`, `--vehicle-level type`, `--no-lighting`, `--no-manoeuvre`, `--with-weather`.

## Choix techniques
- L'agrégation se fait **dans SQL Server** (GROUP BY) : quelques centaines de milliers de lignes remontent au lieu de millions de véhicules.
- Apriori est implémenté avec des comptes pondérés. Le conséquent étant toujours KSI, on cherche les itemsets fréquents parmi les véhicules KSI (le comptage « antécédent ET KSI » est anti-monotone, donc l'élagage Apriori reste valide), puis on calcule la confiance sur tous les véhicules.
- Les valeurs inconnues (-1, codes hors liste) ne créent pas d'item.
