#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BO2 - Dangerous regions and locations : hotspots (DBSCAN)
=========================================================
UK Road Safety - blackberry analytics (3IA 2026)

Objectif
    Trouver automatiquement les "points noirs" : les endroits precis ou les
    collisions mortelles ou graves (KSI) se concentrent, sans fixer a l'avance
    le nombre de zones ni leur forme (contrairement a K-Means).

CRISP-DM
    1 Business understanding : ou investir en premier (radars, carrefours,
                               amenagements) pour sauver le plus de vies ?
    2 Data understanding     : Fact_Collision (latitude / longitude GPS)
                               + Dim_Severity + Dim_Time + Dim_Date
    3 Data preparation       : collisions KSI uniquement (severity_code 1 ou 2),
                               coordonnees valides (Grande-Bretagne), en radians
    4 Modeling               : DBSCAN, distance haversine (distance reelle sur
                               la Terre, en metres)
                               eps         = rayon du voisinage (defaut 150 m)
                               min_samples = nb minimal de collisions KSI dans
                                             ce rayon pour former un point noir
    5 Evaluation             : nombre de hotspots, part de bruit, taille des
                               clusters, courbe k-distance (choix de eps),
                               silhouette (echantillon)
    6 Deployment             : tables dbo.ML_BO2_Hotspots et
                               dbo.ML_BO2_Hotspot_Points dans DW_RoadSafety,
                               affichees dans la page "BO2 Hotspots" de Power BI

Pourquoi DBSCAN ?
    - pas besoin de choisir le nombre de clusters ;
    - trouve des zones de forme quelconque (une route, un carrefour) ;
    - les collisions isolees deviennent du "bruit" (cluster -1) : on ne garde
      que les vraies concentrations, ce qui est exactement un point noir.

Utilisation
    python bo2_dbscan.py                                   # Windows auth, serveur localhost
    python bo2_dbscan.py --server "DESKTOP-1QJIB90"        # nom du serveur affiche dans SSMS
    python bo2_dbscan.py --eps-m 200 --min-samples 8       # autres parametres
    python bo2_dbscan.py --csv-in export.csv --no-sql      # sans SQL Server
    python bo2_dbscan.py --demo --no-sql                   # donnees FICTIVES (test)

Dependances : pandas, numpy, scikit-learn, sqlalchemy, pyodbc
    pip install pandas numpy scikit-learn sqlalchemy pyodbc
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------
# 1. PARAMETRES PAR DEFAUT
# --------------------------------------------------------------------------
SERVER = "localhost"
DATABASE = "DW_RoadSafety"
ODBC_DRIVER = "ODBC Driver 17 for SQL Server"   # ou "ODBC Driver 18 for SQL Server"
SCHEMA = "dbo"
TABLE_HOTSPOTS = "ML_BO2_Hotspots"
TABLE_POINTS = "ML_BO2_Hotspot_Points"

EPS_M = 150          # rayon du voisinage en metres
MIN_SAMPLES = 10     # collisions KSI minimum dans ce rayon (sur la periode)
EARTH_RADIUS_M = 6_371_000

# --------------------------------------------------------------------------
# 2. REQUETE SQL : une ligne par collision KSI geolocalisee
# --------------------------------------------------------------------------
SQL_KSI = """
SELECT
    f.collision_index,
    f.time_key,
    f.location_key,
    CAST(f.latitude  AS FLOAT)                       AS latitude,
    CAST(f.longitude AS FLOAT)                       AS longitude,
    LTRIM(RTRIM(s.severity_code))                    AS severity_code,
    ISNULL(f.number_of_casualties, 0)                AS number_of_casualties,
    dt.[year]                                        AS [year]
FROM dbo.Fact_Collision f
JOIN dbo.Dim_Severity   s  ON s.severity_key = f.severity_key
JOIN dbo.Dim_Time       t  ON t.time_key     = f.time_key
JOIN dbo.Dim_Date       dt ON dt.date_key    = t.date_key
WHERE LTRIM(RTRIM(s.severity_code)) IN ('1','2')
  AND f.latitude IS NOT NULL AND f.longitude IS NOT NULL
  {year_where}
"""


# --------------------------------------------------------------------------
# 3. PREPARATION
# --------------------------------------------------------------------------
def prepare(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    n0 = len(df)
    # Grande-Bretagne uniquement (retire les coordonnees 0,0 ou erronees)
    df = df[df["latitude"].between(49.5, 61.0) & df["longitude"].between(-8.7, 2.1)]
    df = df.drop_duplicates("collision_index")
    df["is_fatal"] = (df["severity_code"].astype(str).str.strip() == "1").astype(int)
    print(f"Collisions KSI lues : {n0:,} | geolocalisees valides : {len(df):,}")
    return df.reset_index(drop=True)


# --------------------------------------------------------------------------
# 4. MODELE : DBSCAN haversine
# --------------------------------------------------------------------------
def run_dbscan(df: pd.DataFrame, eps_m: float, min_samples: int) -> np.ndarray:
    from sklearn.cluster import DBSCAN
    X = np.radians(df[["latitude", "longitude"]].to_numpy())
    model = DBSCAN(eps=eps_m / EARTH_RADIUS_M, min_samples=min_samples,
                   metric="haversine", algorithm="ball_tree", n_jobs=-1)
    t0 = time.time()
    labels = model.fit_predict(X)
    print(f"DBSCAN termine en {time.time() - t0:.1f} s "
          f"(eps = {eps_m:g} m, min_samples = {min_samples})")
    return labels


def haversine_m(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_RADIUS_M * np.arcsin(np.sqrt(a))


# --------------------------------------------------------------------------
# 5. EVALUATION
# --------------------------------------------------------------------------
def k_distance_report(df: pd.DataFrame, k: int, sample: int = 20_000, seed: int = 1):
    """Distance (m) au k-ieme voisin : le 'coude' de cette courbe justifie eps."""
    from sklearn.neighbors import BallTree
    X = np.radians(df[["latitude", "longitude"]].to_numpy())
    tree = BallTree(X, metric="haversine")
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(X), size=min(sample, len(X)), replace=False)
    d, _ = tree.query(X[idx], k=k + 1)
    kd = np.sort(d[:, -1] * EARTH_RADIUS_M)
    qs = [10, 25, 50, 75, 90]
    print(f"k-distance (k = {k}) en metres : "
          + " | ".join(f"p{q} = {np.percentile(kd, q):,.0f}" for q in qs))
    return kd


def silhouette_report(df: pd.DataFrame, labels: np.ndarray, sample: int = 5_000, seed: int = 1):
    from sklearn.metrics import silhouette_score
    m = labels >= 0
    if len(set(labels[m])) < 2:
        print("Silhouette : non calculable (moins de 2 hotspots)")
        return None
    rng = np.random.default_rng(seed)
    idx = np.flatnonzero(m)
    idx = rng.choice(idx, size=min(sample, len(idx)), replace=False)
    X = np.radians(df.loc[idx, ["latitude", "longitude"]].to_numpy())
    s = silhouette_score(X, labels[idx], metric="haversine")
    print(f"Silhouette (points des hotspots, echantillon) : {s:.3f}")
    return float(s)


# --------------------------------------------------------------------------
# 6. TABLES DE SORTIE
# --------------------------------------------------------------------------
def build_outputs(df: pd.DataFrame, labels: np.ndarray, args, silhouette):
    df = df.assign(raw_cluster=labels)
    pts = df[df["raw_cluster"] >= 0].copy()
    if pts.empty:
        return pd.DataFrame(), pd.DataFrame()

    # renumerote : hotspot 1 = celui qui a le plus de collisions KSI
    size = pts.groupby("raw_cluster").agg(n=("collision_index", "size"),
                                          f=("is_fatal", "sum"))
    order = size.sort_values(["n", "f"], ascending=False).index
    remap = {c: i + 1 for i, c in enumerate(order)}
    pts["hotspot_id"] = pts["raw_cluster"].map(remap).astype(int)

    g = pts.groupby("hotspot_id")
    hs = g.agg(
        centroid_lat=("latitude", "mean"),
        centroid_lon=("longitude", "mean"),
        ksi_collisions=("collision_index", "size"),
        fatal_collisions=("is_fatal", "sum"),
        casualties=("number_of_casualties", "sum"),
        first_year=("year", "min"),
        last_year=("year", "max"),
        main_location_key=("location_key", lambda s: int(s.mode().iloc[0])),
    ).reset_index()

    # rayon : 90e percentile de la distance au centre (robuste aux points extremes)
    pts = pts.merge(hs[["hotspot_id", "centroid_lat", "centroid_lon"]], on="hotspot_id")
    pts["dist_to_centre_m"] = haversine_m(pts["latitude"], pts["longitude"],
                                          pts["centroid_lat"], pts["centroid_lon"])
    rad = pts.groupby("hotspot_id")["dist_to_centre_m"].quantile(0.9).rename("radius_m")
    hs = hs.merge(rad, on="hotspot_id")
    hs["radius_m"] = hs["radius_m"].clip(lower=args.eps_m).round(0)
    area_km2 = np.pi * (hs["radius_m"] / 1000) ** 2
    hs["ksi_per_km2"] = (hs["ksi_collisions"] / area_km2).round(1)
    hs["fatal_share"] = (hs["fatal_collisions"] / hs["ksi_collisions"]).round(4)
    hs["hotspot_label"] = "Hotspot " + hs["hotspot_id"].astype(str)
    hs["rank"] = hs["hotspot_id"]

    n_total = len(df)
    hs["total_ksi_collisions"] = n_total
    hs["noise_share"] = round(float((labels < 0).mean()), 4)
    hs["silhouette"] = silhouette
    hs["eps_m"] = args.eps_m
    hs["min_samples"] = args.min_samples
    hs["run_timestamp"] = datetime.now().replace(microsecond=0)

    pts_out = pts[["collision_index", "hotspot_id", "time_key", "location_key",
                   "latitude", "longitude", "year", "is_fatal",
                   "number_of_casualties", "dist_to_centre_m"]].copy()
    pts_out["dist_to_centre_m"] = pts_out["dist_to_centre_m"].round(0)
    return hs, pts_out


# --------------------------------------------------------------------------
# 7. ENTREES / SORTIES
# --------------------------------------------------------------------------
def make_engine(args):
    from sqlalchemy import create_engine
    from sqlalchemy.engine import URL
    if args.auth == "windows":
        odbc = (f"DRIVER={{{args.driver}}};SERVER={args.server};DATABASE={args.database};"
                "Trusted_Connection=yes;TrustServerCertificate=yes;")
    else:
        odbc = (f"DRIVER={{{args.driver}}};SERVER={args.server};DATABASE={args.database};"
                f"UID={args.user};PWD={args.password};TrustServerCertificate=yes;")
    return create_engine(URL.create("mssql+pyodbc", query={"odbc_connect": odbc}),
                         fast_executemany=True)


def read_from_sql(args) -> pd.DataFrame:
    conds = []
    if args.year_from:
        conds.append(f"AND dt.[year] >= {int(args.year_from)}")
    if args.year_to:
        conds.append(f"AND dt.[year] <= {int(args.year_to)}")
    print(f"Lecture de {args.database} sur {args.server}...")
    return pd.read_sql(SQL_KSI.format(year_where=" ".join(conds)), make_engine(args))


def write_to_sql(hs: pd.DataFrame, pts: pd.DataFrame, args):
    from sqlalchemy import types as T
    engine = make_engine(args)
    hs.to_sql(TABLE_HOTSPOTS, engine, schema=SCHEMA, if_exists="replace", index=False,
              dtype={"hotspot_label": T.NVARCHAR(50), "run_timestamp": T.DateTime()},
              chunksize=1000)
    pts.to_sql(TABLE_POINTS, engine, schema=SCHEMA, if_exists="replace", index=False,
               dtype={"collision_index": T.NVARCHAR(20)}, chunksize=2000)
    print(f"Tables [{SCHEMA}].[{TABLE_HOTSPOTS}] ({len(hs):,} lignes) et "
          f"[{SCHEMA}].[{TABLE_POINTS}] ({len(pts):,} lignes) ecrites dans {args.database}.")


def synthetic_demo(seed: int = 7) -> pd.DataFrame:
    """Donnees FICTIVES uniquement pour tester le script. Ne jamais presenter."""
    rng = np.random.default_rng(seed)
    n_bg = 60_000
    lat = rng.uniform(50.5, 55.5, n_bg)
    lon = rng.uniform(-4.5, 1.5, n_bg)
    centres = rng.uniform([51.0, -3.0], [54.0, 0.5], size=(80, 2))
    hot = []
    for c in centres:
        k = rng.integers(15, 120)
        hot.append(c + rng.normal(0, 0.0006, size=(k, 2)))
    hot = np.vstack(hot)
    lat = np.concatenate([lat, hot[:, 0]])
    lon = np.concatenate([lon, hot[:, 1]])
    n = len(lat)
    return pd.DataFrame({
        "collision_index": [f"DEMO{i}" for i in range(n)],
        "time_key": rng.integers(1, 5000, n), "location_key": rng.integers(1, 3000, n),
        "latitude": lat, "longitude": lon,
        "severity_code": rng.choice(["1", "2"], n, p=[.08, .92]),
        "number_of_casualties": rng.integers(1, 4, n),
        "year": rng.integers(2020, 2025, n),
    })


def main(argv=None):
    ap = argparse.ArgumentParser(description="BO2 - hotspots KSI par DBSCAN")
    ap.add_argument("--server", default=SERVER)
    ap.add_argument("--database", default=DATABASE)
    ap.add_argument("--driver", default=ODBC_DRIVER)
    ap.add_argument("--auth", choices=["windows", "sql"], default="windows")
    ap.add_argument("--user")
    ap.add_argument("--password")
    ap.add_argument("--year-from", type=int)
    ap.add_argument("--year-to", type=int)
    ap.add_argument("--eps-m", type=float, default=EPS_M, help="rayon en metres (defaut 150)")
    ap.add_argument("--min-samples", type=int, default=MIN_SAMPLES,
                    help="collisions KSI minimum dans le rayon (defaut 10)")
    ap.add_argument("--csv-in", help="CSV (memes colonnes que la requete SQL)")
    ap.add_argument("--csv-out", default="BO2_hotspots.csv")
    ap.add_argument("--no-sql", action="store_true", help="ne rien ecrire dans SQL Server")
    ap.add_argument("--demo", action="store_true", help="donnees fictives (test uniquement)")
    args = ap.parse_args(argv)

    if args.demo:
        raw = synthetic_demo()
        print("ATTENTION : donnees FICTIVES (--demo), resultats sans valeur analytique.")
    elif args.csv_in:
        raw = pd.read_csv(args.csv_in)
    else:
        raw = read_from_sql(args)

    df = prepare(raw)
    if df.empty:
        sys.exit("Aucune collision KSI geolocalisee : verifier la base / les filtres.")

    k_distance_report(df, args.min_samples)
    labels = run_dbscan(df, args.eps_m, args.min_samples)
    n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
    in_hot = int((labels >= 0).sum())
    print(f"Hotspots trouves : {n_clusters:,} | collisions KSI dans un hotspot : "
          f"{in_hot:,} ({in_hot / len(df):.1%}) | bruit : {(labels < 0).mean():.1%}")
    sil = silhouette_report(df, labels)

    hs, pts = build_outputs(df, labels, args, sil)
    if hs.empty:
        sys.exit("Aucun hotspot : diminuer --min-samples ou augmenter --eps-m.")
    top = hs.head(5)[["hotspot_label", "ksi_collisions", "fatal_collisions",
                      "radius_m", "centroid_lat", "centroid_lon"]]
    print("\nTop 5 hotspots :\n" + top.to_string(index=False))
    print(f"Taille des hotspots (collisions KSI) : median = {hs['ksi_collisions'].median():.0f}, "
          f"max = {hs['ksi_collisions'].max():,}")

    hs.to_csv(args.csv_out, index=False)
    pts.to_csv(args.csv_out.replace(".csv", "_points.csv"), index=False)
    print(f"CSV ecrits : {args.csv_out} et {args.csv_out.replace('.csv', '_points.csv')}")
    if not args.no_sql:
        write_to_sql(hs, pts, args)
        print("Ensuite : Power BI Desktop -> Actualiser.")


if __name__ == "__main__":
    main()
