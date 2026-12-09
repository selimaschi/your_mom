# BO2 – CRISP-DM (DBSCAN hotspots)

**1. Business understanding.** Road authorities have a limited budget: which exact places (junctions, short road sections) concentrate fatal and serious collisions, so that one improvement there protects many people? Success criterion: a ranked list of named black spots with their number of serious collisions.

**2. Data understanding.** Fact table `Fact_Collision` (one row per collision) with GPS `latitude` / `longitude`, linked to `Dim_Severity` (severity_code), `Dim_Time` → `Dim_Date` (year) and `Dim_Location` (local authority). 2020–2024: 117,439 KSI collisions, all geolocated.

**3. Data preparation.** Keep KSI collisions only (severity_code 1 = fatal or 2 = serious, same definition as the dashboard). Remove coordinates outside Great Britain and duplicates. Convert latitude/longitude to radians for the haversine distance.

**4. Modeling.** DBSCAN (scikit-learn), haversine metric (real distance on the Earth).
- `eps = 150 m`: neighbourhood radius ≈ one junction / short road section.
- `min_samples = 10`: at least 10 KSI collisions within 150 m over 2020–2024 (≈ 2 per year at the same spot).
- Why DBSCAN and not K-Means: no number of clusters to choose, clusters of any shape (a road, a junction), isolated crashes become *noise* instead of being forced into a cluster.

**5. Evaluation.**
- k-distance (k = 10): p10 = 313 m, p25 = 517 m, p50 = 922 m → eps = 150 m only keeps the densest places.
- 260 hotspots, 4,690 KSI collisions inside a hotspot (4.0 %), 96 % noise (expected: most serious crashes are isolated).
- Silhouette (haversine, sample) = 0.685 → hotspots are well separated.
- Hotspot size: median 14, max 104 KSI collisions (Hotspot 1, Westminster).

**6. Deployment.** The script writes `dbo.ML_BO2_Hotspots` (one row per hotspot) and `dbo.ML_BO2_Hotspot_Points` (one row per KSI collision in a hotspot) into `DW_RoadSafety`. Power BI page **"BO2 Hotspots (DBSCAN)"**: map of hotspots, ranked table, slider *Min. serious collisions per hotspot* (trigger) and a dynamic story text. The Year slicer filters the points through `Dim_Time`.
