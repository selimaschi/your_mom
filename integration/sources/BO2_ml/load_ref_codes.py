"""
BO2 - Crée la table dbo.Ref_Codes dans la base de staging (SA_RoadSafety)
à partir du guide officiel du DfT ("Road Safety Open Data Guide", fichier .xlsx).

Power BI s'en sert pour afficher le nom des autorités locales
(ex. E09000033 -> Westminster) dans les pages BO2.

Utilisation :
    python load_ref_codes.py --xlsx "dft-road-casualty-statistics-road-safety-open-dataset-data-guide-2024.xlsx"
    python load_ref_codes.py --xlsx guide.xlsx --server localhost --database SA_RoadSafety
"""
from __future__ import annotations

import argparse
import sys

import pandas as pd


def normalise(name: str) -> str:
    return str(name).strip().lower().replace("_", " ")


def read_guide(path: str) -> pd.DataFrame:
    """Trouve la feuille qui contient les colonnes table / field name / code / label."""
    sheets = pd.read_excel(path, sheet_name=None, dtype=str)
    for sheet_name, df in sheets.items():
        cols = {}
        for c in df.columns:
            n = normalise(c)
            if n == "table":
                cols["table_name"] = c
            elif n in ("field name", "field"):
                cols["field_name"] = c
            elif n.startswith("code"):
                cols.setdefault("code", c)
            elif n == "label":
                cols["label"] = c
        if len(cols) == 4:
            out = df[[cols["table_name"], cols["field_name"], cols["code"], cols["label"]]].copy()
            out.columns = ["table_name", "field_name", "code", "label"]
            out = out.dropna(subset=["field_name", "code"])
            for c in out.columns:
                out[c] = out[c].astype(str).str.strip()
            # Les lignes "table" vides suivent souvent la ligne du dessus dans le guide
            out["table_name"] = out["table_name"].replace({"nan": None}).ffill().str.lower()
            out["field_name"] = out["field_name"].str.lower()
            out = out[out["label"] != "nan"].drop_duplicates()
            print(f"Feuille utilisée : '{sheet_name}' ({len(out)} codes)")
            return out
    sys.exit("Aucune feuille avec les colonnes 'table', 'field name', 'code/format' et 'label' "
             "n'a été trouvée dans ce fichier. Vérifiez qu'il s'agit bien du guide DfT.")


def make_engine(args):
    from sqlalchemy import create_engine
    from sqlalchemy.engine import URL
    odbc = (f"DRIVER={{{args.driver}}};SERVER={args.server};DATABASE={args.database};"
            "Trusted_Connection=yes;TrustServerCertificate=yes;")
    return create_engine(URL.create("mssql+pyodbc", query={"odbc_connect": odbc}),
                         fast_executemany=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--xlsx", required=True, help="Guide DfT (.xlsx)")
    p.add_argument("--server", default="localhost")
    p.add_argument("--database", default="SA_RoadSafety")
    p.add_argument("--driver", default="ODBC Driver 17 for SQL Server")
    args = p.parse_args()

    codes = read_guide(args.xlsx)
    la = codes[(codes["table_name"] == "collision")
               & (codes["field_name"] == "local_authority_ons_district")]
    print(f"Autorités locales trouvées : {len(la)}")
    if la.empty:
        print("ATTENTION : aucun code 'local_authority_ons_district' pour la table 'collision'. "
              "Les pages BO2 afficheront les codes ONS au lieu des noms.")

    from sqlalchemy import types as T
    engine = make_engine(args)
    codes.to_sql("Ref_Codes", engine, schema="dbo", if_exists="replace", index=False,
                 dtype={"table_name": T.NVARCHAR(100), "field_name": T.NVARCHAR(200),
                        "code": T.NVARCHAR(100), "label": T.NVARCHAR(500)})
    print(f"Table {args.database}.dbo.Ref_Codes créée sur {args.server} ({len(codes)} lignes).")


if __name__ == "__main__":
    main()
