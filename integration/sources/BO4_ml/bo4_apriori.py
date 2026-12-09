#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BO4 - Drivers and vehicles : association rules (Apriori)
=========================================================
UK Road Safety - blackberry analytics (3IA 2026)

Objectif (presentation, slides 6, 8, 12)
    Trouver les combinaisons conducteur + vehicule (+ contexte) liees aux
    accidents graves, par exemple "jeune conducteur + moto + route rurale",
    avec leur taux de gravite.  Evaluation : support, confiance (et lift).

CRISP-DM
    1 Business understanding : quelles combinaisons conducteur/vehicule
                               concentrent les collisions mortelles/graves ?
    2 Data understanding     : Fact_Vehicle + dimensions (SQL Server)
    3 Data preparation       : decodage des codes STATS19, discretisation,
                               un "item" par attribut, consequent = KSI
    4 Modeling               : Apriori (implementation ci-dessous)
    5 Evaluation             : support, confiance, lift, regles productives
    6 Deployment             : table dbo.ML_BO4_Rules dans DW_RoadSafety,
                               affichee dans la page 5 de Power BI

Definitions (alignees sur le dashboard Power BI)
    transaction  = un vehicule implique dans une collision (grain Fact_Vehicle)
    KSI          = severity_code IN ('1','2')  (mortel ou grave)
    support      = vehicules (antecedent ET KSI) / tous les vehicules
    confiance    = vehicules (antecedent ET KSI) / vehicules (antecedent)
                   = "Severity Rate" du dashboard pour ce profil
    lift         = confiance / taux de gravite global  (= "Risk Index")

Utilisation
    # Windows, authentification Windows (par defaut)
    uv run ml/bo4_apriori.py

    # login SQL
    uv run ml/bo4_apriori.py --auth sql --user sa --password "***"

    # sans SQL Server : lit un CSV agrege (voir --csv-in) et ecrit un CSV
    uv run ml/bo4_apriori.py --csv-in echantillon.csv --no-sql

    # essai sans aucune donnee (donnees synthetiques, NE PAS presenter)
    uv run ml/bo4_apriori.py --demo --no-sql

Dependances : pandas, numpy, sqlalchemy, pyodbc  (uv sync, voir pyproject.toml)
"""

from __future__ import annotations

import argparse
import itertools
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------
# 1. PARAMETRES PAR DEFAUT (modifiables en ligne de commande)
# --------------------------------------------------------------------------
SERVER = "SELIM"
DATABASE = "DW_RoadSafety"
ODBC_DRIVER = "ODBC Driver 17 for SQL Server"   # ou "ODBC Driver 18 for SQL Server"
TARGET_TABLE = "ML_BO4_Rules"
TARGET_SCHEMA = "dbo"

MIN_SUPPORT = 0.005      # 0,5 % de tous les vehicules
MIN_CONFIDENCE = 0.30    # 30 %
MIN_LIFT = 1.5
MAX_LEN = 4              # nombre maximal d'items dans l'antecedent
MIN_IMPROVEMENT = 0.02   # regle "productive" : +2 points de confiance vs sous-regles

# --------------------------------------------------------------------------
# 2. REQUETE SQL (agregation cote serveur : quelques centaines de milliers de
#    lignes au lieu de plusieurs millions de vehicules)
# --------------------------------------------------------------------------
SQL_AGG = """
SELECT
    LTRIM(RTRIM(d.age_band_of_driver))      AS age_band_of_driver,
    LTRIM(RTRIM(d.sex_of_driver))           AS sex_of_driver,
    LTRIM(RTRIM(v.vehicle_type))            AS vehicle_type,
    LTRIM(RTRIM(l.urban_or_rural_area))     AS urban_or_rural_area,
    t.[hour]                                AS [hour],
    LTRIM(RTRIM(m.vehicle_manoeuvre))       AS vehicle_manoeuvre,
    LTRIM(RTRIM(c.light_conditions))        AS light_conditions,
    LTRIM(RTRIM(c.weather_conditions))      AS weather_conditions,
    CASE WHEN LTRIM(RTRIM(s.severity_code)) IN ('1','2') THEN 1 ELSE 0 END AS ksi,
    SUM(CAST(f.vehicle_count AS BIGINT))    AS n
FROM dbo.Fact_Vehicle   f
JOIN dbo.Dim_Driver     d ON d.driver_key     = f.driver_key
JOIN dbo.Dim_Vehicle    v ON v.vehicle_key    = f.vehicle_key
JOIN dbo.Dim_Location   l ON l.location_key   = f.location_key
JOIN dbo.Dim_Time       t ON t.time_key       = f.time_key
JOIN dbo.Dim_Manoeuvre  m ON m.manoeuvre_key  = f.manoeuvre_key
JOIN dbo.Dim_Conditions c ON c.conditions_key = f.conditions_key
JOIN dbo.Dim_Severity   s ON s.severity_key   = f.severity_key
{year_join}
{year_where}
GROUP BY
    LTRIM(RTRIM(d.age_band_of_driver)), LTRIM(RTRIM(d.sex_of_driver)),
    LTRIM(RTRIM(v.vehicle_type)),       LTRIM(RTRIM(l.urban_or_rural_area)),
    t.[hour],                           LTRIM(RTRIM(m.vehicle_manoeuvre)),
    LTRIM(RTRIM(c.light_conditions)),   LTRIM(RTRIM(c.weather_conditions)),
    CASE WHEN LTRIM(RTRIM(s.severity_code)) IN ('1','2') THEN 1 ELSE 0 END
"""
SQL_YEAR_JOIN = "JOIN dbo.Dim_Date dt ON dt.date_key = t.date_key"

# --------------------------------------------------------------------------
# 3. DECODAGE (meme logique que les colonnes DAX du modele Power BI)
# --------------------------------------------------------------------------
AGE = {1: "0-5", 2: "6-10", 3: "11-15", 4: "16-20", 5: "21-25", 6: "26-35",
       7: "36-45", 8: "46-55", 9: "56-65", 10: "66-75", 11: "Over 75"}
SEX = {1: "Male", 2: "Female"}
AREA = {1: "Urban", 2: "Rural"}
LIGHT = {1: "Daylight", 4: "Night, street lit", 5: "Night, street unlit",
         6: "Night, no street lighting", 7: "Night, lighting unknown"}
WEATHER = {1: "Clear", 2: "Rain", 3: "Snow", 4: "Clear + high winds",
           5: "Rain + high winds", 6: "Snow + high winds", 7: "Fog / mist", 8: "Other"}
MANOEUVRE = {1: "Reversing", 2: "Parked", 3: "Waiting to go ahead", 4: "Slowing / stopping",
             5: "Moving off", 6: "U-turn", 7: "Turning left", 8: "Waiting to turn left",
             9: "Turning right", 10: "Waiting to turn right", 11: "Changing lane to left",
             12: "Changing lane to right", 13: "Overtaking moving vehicle",
             14: "Overtaking stationary vehicle", 15: "Overtaking on the right",
             19: "Going straight", 20: "Parking"}
VEHICLE_TYPE = {1: "Bicycle", 2: "Motorcycle <=50cc", 3: "Motorcycle <=125cc",
                4: "Motorcycle 125-500cc", 5: "Motorcycle >500cc", 8: "Taxi / ride-hailing",
                9: "Car", 10: "Minibus", 11: "Bus / Coach", 16: "Horse",
                17: "Agricultural vehicle", 18: "Tram", 19: "Van <=3.5t",
                20: "HGV 3.5-7.5t", 21: "HGV >=7.5t", 22: "Mobility scooter",
                23: "Electric motorcycle", 33: "Motorised e-scooter", 90: "Other",
                97: "Motorcycle (cc unknown)", 98: "Goods vehicle (weight unknown)"}


def vehicle_group(code: int) -> str | None:
    if code in (9, 8):
        return "Car"
    if code in (2, 3, 4, 5, 23, 97):
        return "Motorcycle"
    if code == 1:
        return "Bicycle"
    if code in (10, 11):
        return "Bus / Coach"
    if code in (19, 20, 21, 98):
        return "Van / Heavy goods vehicle"
    return "Other"


TYPE_TO_GROUP = {name: vehicle_group(code) for code, name in VEHICLE_TYPE.items()}


def time_of_day(hour) -> str | None:
    if pd.isna(hour) or hour < 0:
        return None
    h = int(hour)
    if h <= 5:
        return "Night (00-05)"
    if h <= 9:
        return "Morning (06-09)"
    if h <= 15:
        return "Midday (10-15)"
    if h <= 19:
        return "Evening (16-19)"
    return "Late evening (20-23)"


def leading_int(value):
    """'9 Car' -> 9 ; '9' -> 9 ; '-1', None, 'nan' -> NaN (inconnu)."""
    if value is None:
        return np.nan
    m = re.match(r"\s*(-?\d+)", str(value))
    return float(m.group(1)) if m else np.nan


def decode(series: pd.Series, mapping: dict) -> pd.Series:
    """Code STATS19 -> libelle ; tout code absent (dont -1) devient NaN = inconnu."""
    return series.map(leading_int).map(lambda c: mapping.get(int(c)) if pd.notna(c) else None)


# Attributs utilisables comme items : nom de colonne de sortie -> libelle d'affichage
ATTRIBUTES = {
    "age_group": "Age",
    "vehicle_group": "Vehicle",
    "vehicle_type": "Vehicle",
    "area_type": "Area",
    "driver_sex": "Sex",
    "time_of_day": "Time",
    "manoeuvre": "Manoeuvre",
    "lighting": "Light",
    "weather": "Weather",
}
# Libelle compact d'une regle : "Motorcycle + Age 21-25 + Rural road"
LABEL_ORDER = ["vehicle_group", "vehicle_type", "age_group", "driver_sex", "area_type",
               "time_of_day", "manoeuvre", "lighting", "weather"]
LABEL_FMT = {"vehicle_group": "{}", "vehicle_type": "{}", "age_group": "Age {}",
             "driver_sex": "{} driver", "area_type": "{} road", "time_of_day": "{}",
             "manoeuvre": "{}", "lighting": "{}", "weather": "{}"}

# Colonnes ecrites dans la table de regles (un champ par attribut, 'Any' si absent)
RULE_COLUMNS = ["age_group", "vehicle_group", "area_type", "driver_sex",
                "time_of_day", "manoeuvre", "lighting", "weather"]


def prepare(df: pd.DataFrame, items: list[str]) -> pd.DataFrame:
    """Decode les codes et ne garde que les colonnes d'items + ksi + n."""
    out = pd.DataFrame({"ksi": df["ksi"].astype(int), "n": df["n"].astype("int64")})
    vt_code = df["vehicle_type"].map(leading_int)
    out["age_group"] = decode(df["age_band_of_driver"], AGE)
    out["driver_sex"] = decode(df["sex_of_driver"], SEX)
    out["area_type"] = decode(df["urban_or_rural_area"], AREA)
    out["vehicle_type"] = vt_code.map(lambda c: VEHICLE_TYPE.get(int(c)) if pd.notna(c) else None)
    out["vehicle_group"] = vt_code.map(lambda c: vehicle_group(int(c)) if pd.notna(c) else None)
    out["time_of_day"] = df["hour"].map(time_of_day)
    out["manoeuvre"] = decode(df["vehicle_manoeuvre"], MANOEUVRE)
    out["lighting"] = decode(df["light_conditions"], LIGHT)
    out["weather"] = decode(df["weather_conditions"], WEATHER)
    keep = ["ksi", "n"] + [i for i in items]
    return out[keep]


# --------------------------------------------------------------------------
# 4. APRIORI (ponderee, consequent = KSI)
# --------------------------------------------------------------------------
def build_transactions(df: pd.DataFrame, items: list[str]):
    """
    Regroupe les vehicules par combinaison distincte d'attributs.
    Retourne :
        item_names  : liste des items 'attribut=valeur'
        item_attr   : attribut de chaque item
        M           : matrice booleenne (combinaisons x items)
        w_all, w_ksi: poids = nb de vehicules / nb de vehicules KSI par combinaison
    Les valeurs inconnues ne creent pas d'item (une regle sur "inconnu" n'a pas de sens).
    """
    g = (df.assign(n_ksi=df["n"] * df["ksi"])
           .groupby(items, dropna=False, observed=True)[["n", "n_ksi"]].sum()
           .reset_index())
    item_names, item_attr, cols = [], [], []
    for attr in items:
        for val in sorted(g[attr].dropna().unique()):
            item_names.append(f"{attr}={val}")
            item_attr.append(attr)
            cols.append((g[attr] == val).to_numpy())
    M = np.column_stack(cols) if cols else np.zeros((len(g), 0), dtype=bool)
    return item_names, item_attr, M, g["n"].to_numpy(np.int64), g["n_ksi"].to_numpy(np.int64)


def apriori_ksi(M, w_all, w_ksi, item_attr, min_count, max_len):
    """
    Apriori classique par niveaux, mais comptes ponderes.
    Un itemset X est retenu si le nombre de vehicules (X ET KSI) >= min_count.
    Cette quantite est anti-monotone, donc l'elagage Apriori reste valide.
    Retourne {frozenset(indices): (n_X, n_X_et_KSI)} pour tous les itemsets frequents.
    """
    n_items = M.shape[1]
    freq: dict[frozenset, tuple[int, int]] = {}
    level = []
    for i in range(n_items):
        k = int(w_ksi[M[:, i]].sum())
        if k >= min_count:
            freq[frozenset([i])] = (int(w_all[M[:, i]].sum()), k)
            level.append((i,))
    size = 1
    while level and size < max_len:
        size += 1
        prev = set(level)
        candidates = set()
        for a, b in itertools.combinations(level, 2):
            if a[:-1] == b[:-1]:                       # jointure Apriori
                c = a + (b[-1],)
                if item_attr[a[-1]] == item_attr[b[-1]]:
                    continue                           # 2 valeurs du meme attribut : impossible
                # elagage : tous les sous-ensembles de taille-1 doivent etre frequents
                if all(sub in prev for sub in itertools.combinations(c, size - 1)):
                    candidates.add(c)
        level = []
        for c in sorted(candidates):
            mask = np.logical_and.reduce([M[:, i] for i in c])
            k = int(w_ksi[mask].sum())
            if k >= min_count:
                freq[frozenset(c)] = (int(w_all[mask].sum()), k)
                level.append(c)
    return freq


def derive_rules(freq, item_names, item_attr, n_total, n_ksi, cfg):
    base = n_ksi / n_total
    rows = []
    for X, (nx, nxk) in freq.items():
        conf = nxk / nx
        lift = conf / base
        support = nxk / n_total
        if support < cfg["min_support"] or conf < cfg["min_confidence"] or lift < cfg["min_lift"]:
            continue
        # regle productive : doit depasser de MIN_IMPROVEMENT la confiance de chaque sous-regle
        if cfg["min_improvement"] > 0 and len(X) > 1:
            best_sub = 0.0
            for r in range(1, len(X)):
                for sub in itertools.combinations(sorted(X), r):
                    s = freq.get(frozenset(sub))
                    if s:
                        best_sub = max(best_sub, s[1] / s[0])
            if conf < best_sub + cfg["min_improvement"]:
                continue
        idx = sorted(X, key=lambda i: item_attr[i])
        rec = {c: "Any" for c in RULE_COLUMNS}
        for i in idx:
            attr, val = item_names[i].split("=", 1)
            if attr == "vehicle_type":
                rec["vehicle_type"] = val
                rec["vehicle_group"] = TYPE_TO_GROUP.get(val, "Other")
            else:
                rec[attr] = val
        rec.setdefault("vehicle_type", "Any")
        label_parts = []
        for i in sorted(idx, key=lambda i: LABEL_ORDER.index(item_attr[i])):
            attr, val = item_names[i].split("=", 1)
            label_parts.append(LABEL_FMT[attr].format(val))
        rec.update(
            rule_label=" + ".join(label_parts),
            antecedent=" AND ".join(item_names[i] for i in idx),
            n_items=len(idx),
            n_vehicles=nx,
            n_ksi=nxk,
            support=support,
            confidence=conf,
            lift=lift,
            severity_rate=conf,
            baseline_severity_rate=base,
        )
        rows.append(rec)
    rules = pd.DataFrame(rows)
    if rules.empty:
        return rules
    rules = rules.sort_values(["lift", "support"], ascending=False).reset_index(drop=True)
    rules.insert(0, "rule_id", np.arange(1, len(rules) + 1))
    rules["rank_by_lift"] = rules["rule_id"]
    rules["rank_by_confidence"] = rules["confidence"].rank(ascending=False, method="first").astype(int)
    return rules


# --------------------------------------------------------------------------
# 5. ENTREES / SORTIES
# --------------------------------------------------------------------------
def make_engine(args):
    from sqlalchemy import create_engine
    from sqlalchemy.engine import URL
    drv = args.driver
    if args.auth == "windows":
        odbc = (f"DRIVER={{{drv}}};SERVER={args.server};DATABASE={args.database};"
                "Trusted_Connection=yes;TrustServerCertificate=yes;")
    else:
        odbc = (f"DRIVER={{{drv}}};SERVER={args.server};DATABASE={args.database};"
                f"UID={args.user};PWD={args.password};TrustServerCertificate=yes;")
    return create_engine(URL.create("mssql+pyodbc", query={"odbc_connect": odbc}),
                         fast_executemany=True)


def read_from_sql(args) -> pd.DataFrame:
    engine = make_engine(args)
    yj = yw = ""
    if args.year_from or args.year_to:
        yj = SQL_YEAR_JOIN
        conds = []
        if args.year_from:
            conds.append(f"dt.[year] >= {int(args.year_from)}")
        if args.year_to:
            conds.append(f"dt.[year] <= {int(args.year_to)}")
        yw = "WHERE " + " AND ".join(conds)
    sql = SQL_AGG.format(year_join=yj, year_where=yw)
    print("Lecture SQL Server (agregation cote serveur)...")
    return pd.read_sql(sql, engine)


def synthetic_demo(n_rows: int = 400_000, seed: int = 7) -> pd.DataFrame:
    """Donnees FICTIVES uniquement pour tester le script. Ne jamais presenter ces regles."""
    rng = np.random.default_rng(seed)
    age = rng.choice([4, 5, 6, 7, 8, 9, 10, 11], n_rows, p=[.08, .12, .22, .2, .15, .1, .08, .05])
    sex = rng.choice([1, 2], n_rows, p=[.65, .35])
    veh = rng.choice([9, 3, 5, 1, 11, 19, 21], n_rows, p=[.7, .04, .03, .05, .03, .1, .05])
    area = rng.choice([1, 2], n_rows, p=[.65, .35])
    hour = rng.integers(0, 24, n_rows)
    man = rng.choice([19, 9, 7, 13, 4, 2], n_rows, p=[.5, .12, .1, .05, .13, .1])
    light = rng.choice([1, 4, 6], n_rows, p=[.7, .2, .1])
    weather = rng.choice([1, 2, 7], n_rows, p=[.8, .17, .03])
    p = np.full(n_rows, 0.14)
    p += 0.35 * (np.isin(veh, [3, 5]) & (area == 2))
    p += 0.20 * (np.isin(veh, [3, 5]) & np.isin(age, [4, 5]))
    p += 0.12 * (np.isin(veh, [1]) & (area == 2))
    p += 0.10 * ((age == 11) & (area == 2))
    p += 0.08 * (light == 6)
    ksi = (rng.random(n_rows) < np.clip(p, 0, .95)).astype(int)
    return pd.DataFrame({
        "age_band_of_driver": age.astype(str), "sex_of_driver": sex.astype(str),
        "vehicle_type": [f"{c} x" for c in veh], "urban_or_rural_area": area.astype(str),
        "hour": hour, "vehicle_manoeuvre": man.astype(str),
        "light_conditions": light.astype(str), "weather_conditions": weather.astype(str),
        "ksi": ksi, "n": 1,
    }).groupby(["age_band_of_driver", "sex_of_driver", "vehicle_type", "urban_or_rural_area",
                "hour", "vehicle_manoeuvre", "light_conditions", "weather_conditions", "ksi"],
               as_index=False)["n"].sum()


def write_to_sql(rules: pd.DataFrame, args):
    from sqlalchemy import types as T
    engine = make_engine(args)
    dtypes = {c: T.NVARCHAR(120) for c in RULE_COLUMNS + ["vehicle_type"]}
    dtypes.update({"rule_label": T.NVARCHAR(400), "antecedent": T.NVARCHAR(600),
                   "run_params": T.NVARCHAR(300),
                   "run_timestamp": T.DateTime(),
                   "support": T.Float(), "confidence": T.Float(), "lift": T.Float(),
                   "severity_rate": T.Float(), "baseline_severity_rate": T.Float(),
                   "n_vehicles": T.BigInteger(), "n_ksi": T.BigInteger(),
                   "n_total_vehicles": T.BigInteger(), "n_total_ksi": T.BigInteger()})
    rules.to_sql(args.table, engine, schema=args.schema, if_exists="replace",
                 index=False, dtype=dtypes, chunksize=1000)
    print(f"Table [{args.schema}].[{args.table}] ecrite dans {args.database} "
          f"({len(rules)} regles).")


def main(argv=None):
    ap = argparse.ArgumentParser(description="BO4 - regles d'association (Apriori) vers KSI")
    ap.add_argument("--server", default=SERVER)
    ap.add_argument("--database", default=DATABASE)
    ap.add_argument("--driver", default=ODBC_DRIVER)
    ap.add_argument("--auth", choices=["windows", "sql"], default="windows")
    ap.add_argument("--user")
    ap.add_argument("--password")
    ap.add_argument("--schema", default=TARGET_SCHEMA)
    ap.add_argument("--table", default=TARGET_TABLE)
    ap.add_argument("--year-from", type=int, help="annee minimale (defaut : toutes)")
    ap.add_argument("--year-to", type=int, help="annee maximale (defaut : toutes)")
    ap.add_argument("--min-support", type=float, default=MIN_SUPPORT)
    ap.add_argument("--min-confidence", type=float, default=MIN_CONFIDENCE)
    ap.add_argument("--min-lift", type=float, default=MIN_LIFT)
    ap.add_argument("--max-len", type=int, default=MAX_LEN)
    ap.add_argument("--min-improvement", type=float, default=MIN_IMPROVEMENT,
                    help="gain minimal de confiance vs sous-regles (0 = garder toutes les regles)")
    ap.add_argument("--vehicle-level", choices=["group", "type"], default="group",
                    help="group = 6 groupes (defaut) ; type = ~20 types de vehicule")
    ap.add_argument("--with-weather", action="store_true", help="ajoute la meteo aux items")
    ap.add_argument("--no-lighting", action="store_true", help="retire la lumiere des items")
    ap.add_argument("--no-manoeuvre", action="store_true", help="retire la manoeuvre des items")
    ap.add_argument("--csv-in", help="CSV agrege (memes colonnes que la requete) au lieu de SQL Server")
    ap.add_argument("--csv-out", default="BO4_rules.csv")
    ap.add_argument("--no-sql", action="store_true", help="ne pas ecrire dans SQL Server (CSV seulement)")
    ap.add_argument("--demo", action="store_true", help="donnees synthetiques (test uniquement)")
    args = ap.parse_args(argv)

    t0 = time.time()
    if args.demo:
        print("!!! MODE DEMO : donnees synthetiques, resultats sans valeur analytique !!!")
        raw = synthetic_demo()
    elif args.csv_in:
        raw = pd.read_csv(args.csv_in, dtype=str)
        raw["ksi"] = pd.to_numeric(raw["ksi"]).astype(int)
        raw["n"] = pd.to_numeric(raw["n"]).astype("int64")
        raw["hour"] = pd.to_numeric(raw["hour"], errors="coerce")
    else:
        raw = read_from_sql(args)
    print(f"{len(raw):,} combinaisons agregees, {int(raw['n'].sum()):,} vehicules.")

    items = ["age_group", "vehicle_type" if args.vehicle_level == "type" else "vehicle_group",
             "area_type", "driver_sex", "time_of_day"]
    if not args.no_manoeuvre:
        items.append("manoeuvre")
    if not args.no_lighting:
        items.append("lighting")
    if args.with_weather:
        items.append("weather")

    data = prepare(raw, items)
    n_total = int(data["n"].sum())
    n_ksi = int((data["n"] * data["ksi"]).sum())
    print(f"Vehicules : {n_total:,} ; KSI : {n_ksi:,} ; taux de gravite global : {n_ksi / n_total:.2%}")

    names, attr, M, w_all, w_ksi = build_transactions(data, items)
    print(f"{M.shape[0]:,} combinaisons distinctes, {M.shape[1]} items.")
    min_count = int(np.ceil(args.min_support * n_total))
    freq = apriori_ksi(M, w_all, w_ksi, attr, min_count, args.max_len)
    print(f"{len(freq):,} itemsets frequents (support >= {args.min_support:.2%}).")

    cfg = dict(min_support=args.min_support, min_confidence=args.min_confidence,
               min_lift=args.min_lift, min_improvement=args.min_improvement)
    rules = derive_rules(freq, names, attr, n_total, n_ksi, cfg)
    if rules.empty:
        print("Aucune regle ne passe les seuils : baisser --min-support / --min-lift.")
        return 1

    rules["n_total_vehicles"] = n_total
    rules["n_total_ksi"] = n_ksi
    rules["run_timestamp"] = datetime.now().replace(microsecond=0)
    rules["run_params"] = (f"support>={args.min_support:g};conf>={args.min_confidence:g};"
                           f"lift>={args.min_lift:g};maxlen={args.max_len};"
                           f"improve>={args.min_improvement:g}")
    for c in ("vehicle_type",):
        if c not in rules:
            rules[c] = "Any"
    first = ["rule_id", "rule_label"] + RULE_COLUMNS + ["vehicle_type"]
    rest = [c for c in rules.columns if c not in first]
    rules = rules[first + rest]

    out = Path(args.csv_out)
    rules.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"{len(rules)} regles -> {out.resolve()}")

    if not args.no_sql and not args.demo:
        try:
            write_to_sql(rules, args)
        except Exception as exc:                                    # noqa: BLE001
            print(f"Ecriture SQL impossible ({exc}). Le CSV {out} reste disponible.", file=sys.stderr)
            return 2

    pd.set_option("display.width", 200, "display.max_colwidth", 70)
    print("\nTop 10 par lift :")
    print(rules.head(10)[["rule_label", "n_vehicles", "support", "confidence", "lift"]]
          .to_string(index=False, formatters={"support": "{:.2%}".format,
                                              "confidence": "{:.1%}".format,
                                              "lift": "{:.2f}".format}))
    print(f"\nTermine en {time.time() - t0:.1f} s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
