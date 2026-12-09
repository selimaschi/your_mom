"""
BO3 - Anticipate road risk: monthly forecast of KSI and collisions (SARIMA).

Reads the monthly series from the data warehouse, validates the model on the most
recent 12 months (MAPE, deck target < 10%), refits on all months, forecasts the next
12 months and writes the result back to the warehouse as dbo.Forecast_Monthly,
which Power BI reads (deck: "predictions written back to the warehouse").

Usage:  python forecast_bo3.py [--server localhost] [--db DW_RoadSafety] [--horizon 12] [--no-write]
Needs:  pandas numpy statsmodels pyodbc
"""
import argparse
import itertools
import warnings

import numpy as np
import pandas as pd
import pyodbc
from statsmodels.tsa.statespace.sarimax import SARIMAX

warnings.filterwarnings("ignore")

SQL_SERIES = """
WITH k AS (
    SELECT d.year, d.month,
           SUM(CASE WHEN s.severity_label = 'Fatal' THEN f.casualty_count ELSE 0 END)
             + SUM(f.casualty_adjusted_severity_serious) AS ksi
    FROM dbo.Fact_Casualty f
    JOIN dbo.Dim_Time t     ON t.time_key = f.time_key
    JOIN dbo.Dim_Date d     ON d.date_key = t.date_key
    JOIN dbo.Dim_Severity s ON s.severity_key = f.severity_key
    GROUP BY d.year, d.month),
c AS (
    SELECT d.year, d.month, SUM(f.collision_count) AS collisions
    FROM dbo.Fact_Collision f
    JOIN dbo.Dim_Time t ON t.time_key = f.time_key
    JOIN dbo.Dim_Date d ON d.date_key = t.date_key
    GROUP BY d.year, d.month)
SELECT k.year, k.month, CAST(k.ksi AS float) AS ksi, CAST(c.collisions AS float) AS collisions
FROM k JOIN c ON c.year = k.year AND c.month = k.month
ORDER BY k.year, k.month;
"""

DDL = """
IF OBJECT_ID('dbo.Forecast_Monthly') IS NOT NULL DROP TABLE dbo.Forecast_Monthly;
CREATE TABLE dbo.Forecast_Monthly (
    month_start   date         NOT NULL,
    metric        varchar(20)  NOT NULL,   -- 'KSI' or 'Collisions'
    actual        float        NULL,
    forecast      float        NULL,
    lower_95      float        NULL,
    upper_95      float        NULL,
    is_forecast   bit          NOT NULL,
    model         varchar(60)  NOT NULL,
    mape_holdout  float        NULL,       -- MAPE on the last 12 known months
    backtest      float        NULL,       -- model prediction for the last 12 known months (trained without them)
    CONSTRAINT PK_Forecast_Monthly PRIMARY KEY (month_start, metric)
);
"""


def covid_dummy(index):
    """Lockdown periods distort 2020-2021: flag them so the model does not learn them."""
    return pd.Series(((index >= "2020-03-01") & (index <= "2021-05-01")).astype(float), index=index, name="covid")


def fit(y, exog, order, seasonal):
    return SARIMAX(y, exog=exog, order=order, seasonal_order=seasonal,
                   enforce_stationarity=True, enforce_invertibility=True).fit(disp=False)


def select_model(y, exog):
    """Small grid search on AIC (keeps the model simple and reproducible)."""
    best = None
    for p, d, q, P, D, Q in itertools.product([0, 1, 2], [1], [0, 1], [0, 1], [1], [0, 1]):
        try:
            res = fit(y, exog, (p, d, q), (P, D, Q, 12))
        except Exception:
            continue
        if np.isfinite(res.aic) and (best is None or res.aic < best[0]):
            best = (res.aic, (p, d, q), (P, D, Q, 12))
    return best[1], best[2]


def forecast_metric(s, horizon):
    s = s.astype(float)
    exog = covid_dummy(s.index).to_frame()
    order, seasonal = select_model(s.iloc[:-12], exog.iloc[:-12])

    # 1) hold-out validation on the last 12 known months
    res_v = fit(s.iloc[:-12], exog.iloc[:-12], order, seasonal)
    pred_v = res_v.get_forecast(12, exog=exog.iloc[-12:]).predicted_mean
    mape = float(np.mean(np.abs((s.iloc[-12:].values - pred_v.values) / s.iloc[-12:].values)))

    # 2) refit on everything and forecast the future
    res = fit(s, exog, order, seasonal)
    fut_idx = pd.date_range(s.index[-1] + pd.offsets.MonthBegin(1), periods=horizon, freq="MS")
    fut_exog = pd.DataFrame({"covid": 0.0}, index=fut_idx)
    fc = res.get_forecast(horizon, exog=fut_exog)
    ci = fc.conf_int(alpha=0.05)
    out = pd.DataFrame({
        "actual": s.reindex(s.index.union(fut_idx)),
        "forecast": fc.predicted_mean.reindex(s.index.union(fut_idx)),
        "lower_95": ci.iloc[:, 0].reindex(s.index.union(fut_idx)),
        "upper_95": ci.iloc[:, 1].reindex(s.index.union(fut_idx)),
    })
    out["backtest"] = pred_v.reindex(s.index.union(fut_idx))
    out["is_forecast"] = out.index.isin(fut_idx)
    label = f"SARIMA{order}x{seasonal[:3]}[12] + covid dummy"
    return out, mape, label


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", default="localhost")
    ap.add_argument("--db", default="DW_RoadSafety")
    ap.add_argument("--horizon", type=int, default=12)
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()

    conn_str = (f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={a.server};DATABASE={a.db};"
                "Trusted_Connection=yes;TrustServerCertificate=yes;")
    drivers = [d for d in pyodbc.drivers() if "SQL Server" in d]
    if "ODBC Driver 17 for SQL Server" not in drivers and drivers:
        conn_str = conn_str.replace("ODBC Driver 17 for SQL Server", sorted(drivers)[-1])

    with pyodbc.connect(conn_str) as cn:
        df = pd.read_sql(SQL_SERIES, cn)
    df["month_start"] = pd.to_datetime(dict(year=df.year, month=df.month, day=1))
    df = df.set_index("month_start").asfreq("MS")
    print(f"{len(df)} months: {df.index.min():%Y-%m} -> {df.index.max():%Y-%m}")

    frames = []
    for col, metric in [("ksi", "KSI"), ("collisions", "Collisions")]:
        out, mape, label = forecast_metric(df[col], a.horizon)
        print(f"{metric:<11} {label}   hold-out MAPE = {mape:.1%}  {'OK (<10%)' if mape < 0.10 else 'ABOVE 10% target'}")
        nxt = out[out.is_forecast]
        print(f"{'':<11} next {a.horizon} months: {nxt.forecast.sum():,.0f}  (95% interval {nxt.lower_95.sum():,.0f} - {nxt.upper_95.sum():,.0f})")
        out = out.reset_index().rename(columns={"index": "month_start"})
        out["metric"], out["model"], out["mape_holdout"] = metric, label[:60], mape
        frames.append(out)
    res = pd.concat(frames, ignore_index=True)

    if a.no_write:
        print(res.tail(14).to_string())
        return
    rows = [(r.month_start.date(), r.metric,
             None if pd.isna(r.actual) else float(r.actual),
             None if pd.isna(r.forecast) else float(r.forecast),
             None if pd.isna(r.lower_95) else float(r.lower_95),
             None if pd.isna(r.upper_95) else float(r.upper_95),
             int(r.is_forecast), r.model, float(r.mape_holdout),
             None if pd.isna(r.backtest) else float(r.backtest)) for r in res.itertuples()]
    with pyodbc.connect(conn_str, autocommit=False) as cn:
        cur = cn.cursor()
        cur.execute(DDL)
        cur.fast_executemany = True
        cur.executemany("INSERT INTO dbo.Forecast_Monthly (month_start, metric, actual, forecast, lower_95, upper_95, is_forecast, model, mape_holdout, backtest) VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
        cn.commit()
    print(f"wrote {len(rows)} rows to {a.db}.dbo.Forecast_Monthly")


if __name__ == "__main__":
    main()
