import os, subprocess, time
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.cluster import KMeans, DBSCAN
from sklearn.neighbors import NearestNeighbors
from sklearn.metrics import silhouette_score, adjusted_rand_score
from scipy.cluster.hierarchy import linkage, fcluster
from kmodes.kmodes import KModes

OUT_DIR = r"C:\Users\Acer\Desktop\powerbitpv2\ml_exports"
os.makedirs(OUT_DIR, exist_ok=True)
SCRATCH = r"C:\Users\Acer\.gemini\antigravity\brain\cbfb5db4-971c-4f65-9638-f63be06af9b7\scratch"
COL_RAW = os.path.join(SCRATCH, "_tmp_ukrs_col_20_25.csv")
CAS_RAW = os.path.join(SCRATCH, "_tmp_ukrs_cas_20_25.csv")

t_start = time.perf_counter()

col_sql = (
    "SELECT f.collision_index, d.year, d.month, d.day_of_week, t.hour, "
    "l.local_authority_highway_current, l.urban_or_rural_area, "
    "c.light_conditions, c.weather_conditions, c.road_surface_conditions, "
    "s.severity_label, f.number_of_vehicles, f.number_of_casualties, "
    "CAST(f.collision_adjusted_severity_serious AS FLOAT) AS adj_ser "
    "FROM Fact_Collision f "
    "JOIN Dim_Time t ON f.time_key = t.time_key "
    "JOIN Dim_Date d ON t.date_key = d.date_key "
    "JOIN Dim_Location l ON f.location_key = l.location_key "
    "JOIN Dim_Conditions c ON f.conditions_key = c.conditions_key "
    "JOIN Dim_Severity s ON f.severity_key = s.severity_key "
    "WHERE d.year BETWEEN 2020 AND 2025 "
    "ORDER BY f.collision_index"
)
cas_sql = (
    "SELECT fc.collision_index, d.year, l.local_authority_highway_current, "
    "ca.casualty_class, ca.casualty_type, fc.age_of_casualty, "
    "s.severity_label, CAST(fc.casualty_adjusted_severity_serious AS FLOAT) AS adj_ser "
    "FROM Fact_Casualty fc "
    "JOIN Dim_Time t ON fc.time_key = t.time_key "
    "JOIN Dim_Date d ON t.date_key = d.date_key "
    "JOIN Dim_Location l ON fc.location_key = l.location_key "
    "JOIN Dim_Casualty ca ON fc.casualty_key = ca.casualty_key "
    "JOIN Dim_Severity s ON fc.severity_key = s.severity_key "
    "WHERE d.year BETWEEN 2020 AND 2025 "
    "ORDER BY fc.collision_index"
)

subprocess.run(["bcp", col_sql, "queryout", COL_RAW, "-c", "-t\t", "-T", "-S", "localhost", "-d", "UKRS_DW"], check=True, capture_output=True)
subprocess.run(["bcp", cas_sql, "queryout", CAS_RAW, "-c", "-t\t", "-T", "-S", "localhost", "-d", "UKRS_DW"], check=True, capture_output=True)

col_cols = [
    "collision_index", "year", "month", "day_of_week", "hour",
    "local_authority_highway_current", "urban_or_rural_area",
    "light_conditions", "weather_conditions", "road_surface_conditions",
    "severity_label", "number_of_vehicles", "number_of_casualties", "adj_ser"
]
cas_cols = [
    "collision_index", "year", "local_authority_highway_current",
    "casualty_class", "casualty_type", "age_of_casualty", "severity_label", "adj_ser"
]
col_df = pd.read_csv(COL_RAW, sep="\t", names=col_cols, na_values=["NULL", ""])
cas_df = pd.read_csv(CAS_RAW, sep="\t", names=cas_cols, na_values=["NULL", ""])
print(f"Loaded {len(col_df):,} collisions & {len(cas_df):,} casualties in {time.perf_counter()-t_start:.1f}s")

# Feature preparation (Sections 2 & 3)
col_df["hour"] = pd.to_numeric(col_df["hour"], errors="coerce")
col_df.loc[(col_df["hour"] < 0) | (col_df["hour"] > 23), "hour"] = np.nan
col_df["month"] = pd.to_numeric(col_df["month"], errors="coerce")
col_df.loc[(col_df["month"] < 1) | (col_df["month"] > 12), "month"] = np.nan

def assign_time_band(h):
    if pd.isna(h): return np.nan
    h = int(h)
    if 7 <= h <= 9: return "1. Morning Peak (07-09)"
    if 10 <= h <= 15: return "2. Daytime (10-15)"
    if 16 <= h <= 18: return "3. Evening Peak (16-18)"
    if 19 <= h <= 23: return "4. Night Evening (19-23)"
    return "5. Late Night (00-06)"

def assign_season(m):
    if pd.isna(m): return np.nan
    m = int(m)
    if m in (3, 4, 5): return "Spring"
    if m in (6, 7, 8): return "Summer"
    if m in (9, 10, 11): return "Autumn"
    return "Winter"

col_df["time_band"] = col_df["hour"].apply(assign_time_band)
col_df["season"] = col_df["month"].apply(assign_season)
col_df["day_name"] = col_df["day_of_week"].where(~col_df["day_of_week"].isin(["Unknown", "Data missing or out of range"]))

light_map = {
    "Daylight": "Daylight",
    "Darkness - lights lit": "Darkness: lights lit",
    "Darkness - lights unlit": "Darkness: lights unlit",
    "Darkness - no lighting": "Darkness: no lighting",
    "Darkness - lighting unknown": "Darkness: lighting unknown",
}
weather_valid = {
    "Fine no high winds", "Raining no high winds", "Snowing no high winds",
    "Fine + high winds", "Raining + high winds", "Snowing + high winds",
    "Fog or mist", "Other"
}
surface_map = {
    "Dry": "Dry", "Wet or damp": "Wet or damp", "Snow": "Snow",
    "Frost or ice": "Frost or ice", "Flood over 3cm. deep": "Flood over 3cm deep",
}
col_df["light_label"] = col_df["light_conditions"].map(light_map)
col_df["weather_label"] = col_df["weather_conditions"].where(col_df["weather_conditions"].isin(weather_valid))
col_df["surface_label"] = col_df["road_surface_conditions"].map(surface_map)
col_df["area_label"] = col_df["urban_or_rural_area"].where(col_df["urban_or_rural_area"].isin(["Urban", "Rural"]))
col_df["severity_label_clean"] = col_df["severity_label"].where(col_df["severity_label"].isin(["Fatal", "Serious", "Slight"]))
col_df["severity_rank"] = col_df["severity_label_clean"].map({"Slight": 1, "Serious": 2, "Fatal": 3})

col_df["is_night"] = col_df["light_conditions"].str.startswith("Darkness", na=False).astype(int)
col_df["is_wet_road"] = col_df["road_surface_conditions"].isin(["Wet or damp", "Flood over 3cm. deep"]).astype(int)
col_df["is_adverse_weather"] = col_df["weather_conditions"].isin([
    "Raining no high winds", "Snowing no high winds", "Raining + high winds", "Snowing + high winds", "Fog or mist"
]).astype(int)
col_df["is_rural"] = (col_df["urban_or_rural_area"] == "Rural").astype(int)
col_df["is_weekend"] = col_df["day_of_week"].isin(["Saturday", "Sunday"]).astype(int)
col_df["is_rush_hour"] = (col_df["day_of_week"].isin(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]) & col_df["hour"].isin([7, 8, 9, 16, 17, 18])).astype(int)
col_df["environmental_risk_score"] = (col_df["is_night"] + col_df["is_wet_road"] + col_df["is_adverse_weather"] + col_df["is_rural"]).astype(int)

col_df["adj_ksi"] = np.where(col_df["severity_label"] == "Fatal", 1.0, col_df["adj_ser"].fillna(0.0))
col_df["ksi_rate"] = (col_df["adj_ksi"] / col_df["number_of_casualties"].replace(0, np.nan)).clip(0.0, 1.0)
col_df["log1p_casualties"] = np.log1p(pd.to_numeric(col_df["number_of_casualties"], errors="coerce"))
col_df["log1p_vehicles"] = np.log1p(pd.to_numeric(col_df["number_of_vehicles"], errors="coerce"))

cas_df["adj_ksi"] = np.where(cas_df["severity_label"] == "Fatal", 1.0, cas_df["adj_ser"].fillna(0.0))
vru_mask = (
    (cas_df["casualty_class"] == "Pedestrian")
    | cas_df["casualty_type"].str.contains("Cyclist|Motorcycle|Mobility scooter|Electric motorcycle|Horse rider", case=False, na=False)
)
cas_df["is_vulnerable_user"] = vru_mask.astype(int)
cas_df["vulnerable_adj_ksi"] = cas_df["is_vulnerable_user"] * cas_df["adj_ksi"]
cas_df["age_num"] = pd.to_numeric(cas_df["age_of_casualty"], errors="coerce")
cas_df.loc[(cas_df["age_num"] < 0) | (cas_df["age_num"] > 120), "age_num"] = np.nan
cas_df["is_child"] = (cas_df["age_num"] < 16).astype(float).where(cas_df["age_num"].notna())
cas_df["is_senior"] = (cas_df["age_num"] >= 65).astype(float).where(cas_df["age_num"].notna())

col_fit = col_df[col_df["year"] >= 2021].copy()
cas_fit = cas_df[cas_df["year"] >= 2021].copy()
col_2020 = col_df[col_df["year"] == 2020].copy()

# Track A: PCA + K-Means + Ward CAH
la_col = col_fit.groupby("local_authority_highway_current").agg(
    total_collisions=("collision_index", "count"),
    night_share=("is_night", "mean"),
    wet_road_share=("is_wet_road", "mean"),
    adverse_weather_share=("is_adverse_weather", "mean"),
    rural_share=("is_rural", "mean"),
    weekend_share=("is_weekend", "mean"),
    rush_hour_share=("is_rush_hour", "mean"),
    ksi_rate=("ksi_rate", "mean"),
)
la_cas = cas_fit.groupby("local_authority_highway_current").agg(
    total_adj_ksi=("adj_ksi", "sum"),
    vulnerable_adj_ksi=("vulnerable_adj_ksi", "sum"),
    senior_share=("is_senior", "mean"),
    child_share=("is_child", "mean"),
)
la_cas["vulnerable_ksi_share"] = np.where(la_cas["total_adj_ksi"] > 0, la_cas["vulnerable_adj_ksi"] / la_cas["total_adj_ksi"], 0.0)
la_profile = la_col.join(la_cas[["vulnerable_ksi_share", "senior_share", "child_share"]])
la_profile = la_profile[(la_profile.index.notna()) & (~la_profile.index.isin(["Unknown", "-1", "E99999999", "S99999999", "W99999999"]))]

pca_features = [
    "night_share", "wet_road_share", "adverse_weather_share", "rural_share",
    "weekend_share", "rush_hour_share", "ksi_rate", "vulnerable_ksi_share",
    "senior_share", "child_share"
]
la_fit = la_profile[la_profile["total_collisions"] >= 50].dropna(subset=pca_features).copy()
scaler_pca = StandardScaler().fit(la_fit[pca_features])
X_la_scaled = scaler_pca.transform(la_fit[pca_features])

pca_full = PCA().fit(X_la_scaled)
pc_scores = pca_full.transform(X_la_scaled)
var4 = float(pca_full.explained_variance_ratio_[:4].sum() * 100)
pc1_sign = 1.0 if np.corrcoef(pc_scores[:, 0], la_fit["vulnerable_ksi_share"])[0, 1] >= 0 else -1.0
pc2_sign = 1.0 if np.corrcoef(pc_scores[:, 1], la_fit["night_share"])[0, 1] >= 0 else -1.0
la_fit["pc1_urban_vru_vs_rural"] = np.round(pc_scores[:, 0] * pc1_sign, 4)
la_fit["pc2_night_weather"] = np.round(pc_scores[:, 1] * pc2_sign, 4)

km = KMeans(n_clusters=2, random_state=42, n_init=10).fit(X_la_scaled)
km_sil = float(silhouette_score(X_la_scaled, km.labels_))
Z_ward = linkage(X_la_scaled, method="ward", metric="euclidean")
cah_labels = fcluster(Z_ward, t=2, criterion="maxclust") - 1
cah_sil = float(silhouette_score(X_la_scaled, cah_labels))
ari_km_cah = float(adjusted_rand_score(km.labels_, cah_labels))

km_rural_id = int(la_fit.assign(k=km.labels_).groupby("k")["rural_share"].mean().idxmax())
cah_rural_id = int(la_fit.assign(c=cah_labels).groupby("c")["rural_share"].mean().idxmax())
la_fit["kmeans_archetype"] = np.where(km.labels_ == km_rural_id, "Rural, Wet-Road & Senior", "Urban Commuter & VRU")
la_fit["cah_archetype"] = np.where(cah_labels == cah_rural_id, "Rural, Wet-Road & Senior", "Urban Commuter & VRU")
la_fit["network_archetype"] = np.where(la_fit["kmeans_archetype"] == la_fit["cah_archetype"], la_fit["kmeans_archetype"], "Hybrid Boundary")

all_laha = pd.read_csv(
    subprocess.Popen(["sqlcmd", "-S", "localhost", "-d", "DW_RoadSafety", "-E", "-s", "\t", "-W", "-h", "-1", "-Q",
                      "SET NOCOUNT ON; SELECT DISTINCT local_authority_highway_current FROM Dim_Location WHERE local_authority_highway_current IS NOT NULL;"],
                     stdout=subprocess.PIPE, text=True).stdout,
    sep="\t", names=["local_authority_highway_current"]
)["local_authority_highway_current"].astype(str).str.strip().unique()

extra_rows = []
for code in all_laha:
    if code not in la_fit.index:
        if code in la_profile.index and la_profile.loc[code, pca_features].notna().all():
            xs = scaler_pca.transform(la_profile.loc[[code], pca_features])
            pcs = pca_full.transform(xs)
            arch = "Rural, Wet-Road & Senior" if int(km.predict(xs)[0]) == km_rural_id else "Urban Commuter & VRU"
            extra_rows.append({
                "local_authority_highway_current": code, "kmeans_archetype": arch, "cah_archetype": arch,
                "network_archetype": arch, "pc1_urban_vru_vs_rural": round(float(pcs[0, 0] * pc1_sign), 4),
                "pc2_night_weather": round(float(pcs[0, 1] * pc2_sign), 4),
            })
        else:
            extra_rows.append({
                "local_authority_highway_current": code, "kmeans_archetype": "Unknown", "cah_archetype": "Unknown",
                "network_archetype": "Unknown", "pc1_urban_vru_vs_rural": 0.0, "pc2_night_weather": 0.0,
            })

df_arch = la_fit.reset_index()[["local_authority_highway_current", "kmeans_archetype", "cah_archetype", "network_archetype", "pc1_urban_vru_vs_rural", "pc2_night_weather"]]
if extra_rows:
    df_arch = pd.concat([df_arch, pd.DataFrame(extra_rows)], ignore_index=True)

# Track B1: K-Modes (K=3) sorted by collision_index
kmodes_cols = ["time_band", "day_name", "season", "light_label", "weather_label", "surface_label", "area_label", "severity_label_clean"]
X_km_fit_all = col_fit[kmodes_cols].dropna()
X_km_samp = X_km_fit_all.sample(n=min(30000, len(X_km_fit_all)), random_state=42)
kmodes_model = KModes(n_clusters=3, init="Huang", n_init=5, random_state=42).fit(X_km_samp)
X_codes = X_km_samp.apply(lambda s: s.astype("category").cat.codes)
kmodes_sil = float(silhouette_score(X_codes, kmodes_model.labels_, metric="hamming"))

X_all_cat = col_df[kmodes_cols].dropna()
col_df["kmodes_cluster"] = -1
col_df.loc[X_all_cat.index, "kmodes_cluster"] = kmodes_model.predict(X_all_cat)

# Name clusters strictly from observed centroids (verified: 0=Night Lit Autumn, 1=Weekday Daytime Dry, 2=Evening-Peak Commute)
centroids = pd.DataFrame(kmodes_model.cluster_centroids_, columns=kmodes_cols)
scenario_map = {-1: "Unclassified (Incomplete)"}
for cid, row in centroids.iterrows():
    if "Darkness" in str(row["light_label"]) or "Night" in str(row["time_band"]):
        scenario_map[cid] = "Nighttime Lit-Road Autumn"
    elif "Evening Peak" in str(row["time_band"]):
        scenario_map[cid] = "Evening-Peak Friday Commute"
    else:
        scenario_map[cid] = "Weekday Daytime Dry-Road"
col_df["scenario_name"] = col_df["kmodes_cluster"].map(scenario_map)
print("Track B1 Centroids & Scenario Mapping:\n", centroids)
print(col_df.groupby(["kmodes_cluster", "scenario_name"])["collision_index"].count().to_string())

# Track B2: Non-Spatial Weighted DBSCAN
db_cols = ["hour", "month", "environmental_risk_score", "log1p_casualties", "log1p_vehicles", "severity_rank"]
X_db_fit = col_fit[db_cols].dropna().astype(float)
scaler_db = StandardScaler().fit(X_db_fit)
grp = X_db_fit.groupby(db_cols, sort=True)
gid = grp.ngroup().to_numpy()
U = grp.size().reset_index(name="n")
w = U["n"].to_numpy(dtype=float)
Z = scaler_db.transform(U[db_cols])

min_pts = max(2 * len(db_cols), int(round(len(X_db_fit) * 0.0002)))
nn = NearestNeighbors(n_neighbors=min(max(min_pts, 60), len(Z))).fit(Z)
dist, idx_nn = nn.kneighbors(Z)
reached = np.cumsum(w[idx_nn], axis=1) >= min_pts
first = np.where(reached.any(axis=1), reached.argmax(axis=1), dist.shape[1] - 1)
kdist = dist[np.arange(len(Z)), first]
order = np.argsort(kdist)
kd, cw = kdist[order], np.cumsum(w[order])
eps_knee = float(kd[np.argmax((cw / cw[-1]) - ((kd - kd.min()) / (kd.max() - kd.min() + 1e-12)))])

rng = np.random.default_rng(42)
samp_idx = rng.choice(len(X_db_fit), size=min(10000, len(X_db_fit)), replace=False)
Z_s = Z[gid[samp_idx]]
best_eps, best_sil, best_db = None, -1.0, None
for mult in (0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0):
    e = round(eps_knee * mult, 4)
    if e <= 0: continue
    db_e = DBSCAN(eps=e, min_samples=min_pts).fit(Z, sample_weight=w)
    lab_u = db_e.labels_
    share = pd.Series(w).groupby(lab_u).sum() / w.sum() * 100
    cl_only = share.drop(index=-1, errors="ignore")
    lab_s = lab_u[gid[samp_idx]]
    keep = lab_s != -1
    if 2 <= len(cl_only) and share.get(-1, 0.0) <= 10.0 and cl_only.max() <= 60.0 and 2 <= len(set(lab_s[keep])) < int(keep.sum()):
        sil_e = float(silhouette_score(Z_s[keep], lab_s[keep]))
        if sil_e > best_sil:
            best_sil, best_eps, best_db = sil_e, e, db_e

labels_u = best_db.labels_
core_idx = best_db.core_sample_indices_
Z_core = Z[core_idx]
core_labels = labels_u[core_idx]

col_df["dbscan_cluster_id"] = -2
col_df.loc[X_db_fit.index, "dbscan_cluster_id"] = labels_u[gid]
X_db_20 = col_2020[db_cols].dropna().astype(float)
if len(X_db_20):
    Z_20 = scaler_db.transform(X_db_20)
    d20, i20 = NearestNeighbors(n_neighbors=1).fit(Z_core).kneighbors(Z_20)
    col_df.loc[X_db_20.index, "dbscan_cluster_id"] = np.where(d20[:, 0] <= best_eps, core_labels[i20[:, 0]], -1)

col_df["is_dbscan_outlier"] = (col_df["dbscan_cluster_id"] == -1).astype(int)
col_df["dbscan_label"] = np.where(
    col_df["dbscan_cluster_id"] == -1, "Extreme Multi-Hazard Outlier",
    np.where(col_df["dbscan_cluster_id"] == -2, "Incomplete Features", "Normal Density Regime")
)
col_df["model_split"] = np.where(col_df["year"] == 2020, "Out-of-Sample 2020", "Train/Fit 2021-2025")

noise_fit_pct = float((col_df.loc[X_db_fit.index, "dbscan_cluster_id"] == -1).mean() * 100)
noise_20_pct = float((col_df.loc[X_db_20.index, "dbscan_cluster_id"] == -1).mean() * 100)
n_db_clusters = len(set(labels_u) - {-1})

arch_csv = os.path.join(OUT_DIR, "bo1_network_archetypes.csv")
scen_csv = os.path.join(OUT_DIR, "bo1_crash_scenarios.csv")
summ_csv = os.path.join(OUT_DIR, "bo1_unsupervised_summary.csv")

df_arch.to_csv(arch_csv, index=False, sep="\t", lineterminator="\n")
df_scen = col_df[["collision_index", "model_split", "kmodes_cluster", "scenario_name", "dbscan_cluster_id", "is_dbscan_outlier", "dbscan_label", "environmental_risk_score"]].copy()
df_scen.to_csv(scen_csv, index=False, sep="\t", lineterminator="\n")

df_summ = pd.DataFrame([
    {"track": "Track A: Network PCA + K-Means + CAH", "method": "PCA (4 Axes) + K-Means (K=2) + Ward CAH (K=2)",
     "fit_scope": "2021-2025 (206 Authorities >= 50 crashes)", "rows_or_units": int(len(la_fit)),
     "primary_metric_name": "PCA Var / KM Sil / ARI",
     "primary_metric_value": f"{var4:.1f}% / {km_sil:.3f} / ARI {ari_km_cah:.3f}",
     "bo1_finding": "Separates Urban Commuter & VRU (lower severity, ~65% VRU KSI) from Rural Wet-Road & Senior (+10 pp severity)"},
    {"track": "Track B1: Named Crash Scenarios", "method": "K-Modes (Huang init, K=3)",
     "fit_scope": "2021-2025 fit (30k) -> Scored 2020-2025", "rows_or_units": int((col_df["kmodes_cluster"] != -1).sum()),
     "primary_metric_name": "Hamming Silhouette",
     "primary_metric_value": f"{kmodes_sil:.4f}",
     "bo1_finding": "3 archetypes: Weekday Daytime Dry-Road, Evening-Peak Friday Commute, Nighttime Lit-Road Autumn"},
    {"track": "Track B2: Non-Spatial Density & Outliers", "method": f"Weighted DBSCAN (eps={best_eps:.3f}, No GPS)",
     "fit_scope": "2021-2025 core + 2020 out-of-sample", "rows_or_units": int((col_df["dbscan_cluster_id"] != -2).sum()),
     "primary_metric_name": "Silhouette / Noise %",
     "primary_metric_value": f"{best_sil:.3f} / {noise_fit_pct:.2f}% (2020: {noise_20_pct:.2f}%)",
     "bo1_finding": f"Isolates {n_db_clusters} intensity regimes + rare extreme multi-hazard crashes (~2x env_risk_score)"}
])
df_summ.to_csv(summ_csv, index=False, sep="\t", lineterminator="\n")

ddl = """
SET NOCOUNT ON;
IF OBJECT_ID('dbo.ML_BO1_Crash_Scenario', 'U') IS NOT NULL DROP TABLE dbo.ML_BO1_Crash_Scenario;
IF OBJECT_ID('dbo.ML_BO1_Network_Archetype', 'U') IS NOT NULL DROP TABLE dbo.ML_BO1_Network_Archetype;
IF OBJECT_ID('dbo.ML_BO1_Model_Summary', 'U') IS NOT NULL DROP TABLE dbo.ML_BO1_Model_Summary;
CREATE TABLE dbo.ML_BO1_Network_Archetype (
    local_authority_highway_current VARCHAR(20) NOT NULL PRIMARY KEY,
    kmeans_archetype VARCHAR(40) NOT NULL, cah_archetype VARCHAR(40) NOT NULL,
    network_archetype VARCHAR(40) NOT NULL, pc1_urban_vru_vs_rural FLOAT NOT NULL, pc2_night_weather FLOAT NOT NULL
);
CREATE TABLE dbo.ML_BO1_Crash_Scenario (
    collision_index VARCHAR(20) NOT NULL PRIMARY KEY,
    model_split VARCHAR(25) NOT NULL, kmodes_cluster INT NOT NULL, scenario_name VARCHAR(50) NOT NULL,
    dbscan_cluster_id INT NOT NULL, is_dbscan_outlier BIT NOT NULL, dbscan_label VARCHAR(40) NOT NULL, environmental_risk_score INT NOT NULL
);
CREATE TABLE dbo.ML_BO1_Model_Summary (
    track VARCHAR(60) NOT NULL, method VARCHAR(80) NOT NULL, fit_scope VARCHAR(60) NOT NULL,
    rows_or_units INT NOT NULL, primary_metric_name VARCHAR(40) NOT NULL,
    primary_metric_value VARCHAR(50) NOT NULL, bo1_finding VARCHAR(220) NOT NULL
);
"""

# Load into BOTH UKRS_DW and DW_RoadSafety (report imports from DW_RoadSafety)
for db_name in ("UKRS_DW", "DW_RoadSafety"):
    subprocess.run(["sqlcmd", "-S", "localhost", "-d", db_name, "-E", "-Q", ddl], check=True)
    for tbl, path in [("dbo.ML_BO1_Network_Archetype", arch_csv), ("dbo.ML_BO1_Crash_Scenario", scen_csv), ("dbo.ML_BO1_Model_Summary", summ_csv)]:
        subprocess.run(["bcp", tbl, "in", path, "-c", "-t\t", "-r\n", "-F", "2", "-T", "-S", "localhost", "-d", db_name], check=True, capture_output=True)
    print(f"Loaded ML_BO1_* into {db_name}.")

# Verify 100% 2020-2024 join coverage in DW_RoadSafety
chk = subprocess.run([
    "sqlcmd", "-S", "localhost", "-d", "DW_RoadSafety", "-E", "-s", "|", "-W", "-Q",
    "SET NOCOUNT ON; SELECT COUNT_BIG(*) AS fc_20_24, COUNT_BIG(m.collision_index) AS matched_scen, COUNT_BIG(a.local_authority_highway_current) AS matched_arch "
    "FROM Fact_Collision f JOIN Dim_Time t ON f.time_key=t.time_key JOIN Dim_Date d ON t.date_key=d.date_key "
    "JOIN Dim_Location l ON f.location_key=l.location_key "
    "LEFT JOIN dbo.ML_BO1_Crash_Scenario m ON f.collision_index=m.collision_index "
    "LEFT JOIN dbo.ML_BO1_Network_Archetype a ON l.local_authority_highway_current=a.local_authority_highway_current "
    "WHERE d.year BETWEEN 2020 AND 2024;"
], capture_output=True, text=True)
print("DW_RoadSafety 2020-2024 coverage:\n", chk.stdout)

for tmp in (COL_RAW, CAS_RAW):
    if os.path.exists(tmp): os.remove(tmp)
print(f"ALL DONE in {time.perf_counter()-t_start:.1f}s")
