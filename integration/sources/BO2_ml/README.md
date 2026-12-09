# BO2 – Hotspots of fatal & serious crashes (DBSCAN)

ML part of BO2 (*Dangerous regions and locations*): find the exact places where
fatal or serious (KSI) collisions concentrate, using **DBSCAN** on GPS coordinates.

## Run
```bash
pip install pandas numpy scikit-learn sqlalchemy pyodbc
python bo2_dbscan.py                                # Windows auth, server = localhost
python bo2_dbscan.py --server "YOUR_SERVER_NAME"    # the name shown in SSMS "Connect"
python bo2_dbscan.py --driver "ODBC Driver 18 for SQL Server"
python bo2_dbscan.py --eps-m 200 --min-samples 8    # other parameters
```
The script writes `dbo.ML_BO2_Hotspots` and `dbo.ML_BO2_Hotspot_Points` into
`DW_RoadSafety` **and** two CSV files next to it. Then: Power BI Desktop → Refresh.

`--demo --no-sql` generates **fake** data to test the install only.

## Definitions
| Term | Definition |
|---|---|
| Point | one KSI collision (severity_code 1 or 2) with valid latitude/longitude |
| eps | neighbourhood radius, in metres on the Earth (haversine distance). Default **150 m** ≈ one junction / short road section |
| min_samples | KSI collisions needed inside eps to form a hotspot. Default **10** over 2020–2024 (≈ 2 per year at the same spot) |
| Hotspot | a DBSCAN cluster. Hotspot 1 = most KSI collisions |
| Noise | isolated KSI collisions (label -1), not kept: they are not a "black spot" |
| Radius | 90th percentile of the distance of the hotspot's collisions to its centre |

## Why DBSCAN (and not K-Means)
- No need to choose the number of clusters in advance.
- Finds clusters of any shape (a junction, a stretch of road).
- Isolated crashes become noise instead of being forced into a cluster — which is exactly what a "black spot" analysis needs.
- Haversine distance = real distance in metres, so eps means something concrete.

## Evaluation printed by the script
- **k-distance percentiles** (distance to the k-th neighbour): justifies the eps choice.
- Number of hotspots, % of KSI collisions inside a hotspot, % noise, median / max size.
- **Silhouette** (haversine, sample of clustered points): how well separated the hotspots are.

## Output tables
- `ML_BO2_Hotspots`: one row per hotspot (centre lat/long, KSI and fatal collisions, casualties, radius, KSI per km², main location_key, run parameters).
- `ML_BO2_Hotspot_Points`: one row per KSI collision inside a hotspot (hotspot_id, time_key, location_key, lat/long, year, is_fatal). In Power BI it links to Dim_Time (so the Year filter works), Dim_Location and ML_BO2_Hotspots.
