# How to Run the BO1 Dashboard on Your Computer

**Project:** UK Road Safety — BO1 (*When, Conditions & Who*)  
**Team:** Blackberry Analytics (`Blackberry_Analytics_Theme.json`)  
**Data Source:** SQL Server `localhost` -> `DW_RoadSafety` (`2020–2024`)

---

## Before You Start
Make sure you have:
1. **Power BI Desktop** installed (a version that opens `.pbip` files).
2. **SQL Server** running on your computer with **`DW_RoadSafety`** already created and loaded by **`ETL-MASTER-master`** (`Fact_Collision`, `Fact_Casualty`, `Dim_Date`, `Dim_Time`, `Dim_Severity`, `Dim_Conditions`, `Dim_Casualty`, `Dim_Position`, `Dim_Location`).
3. **SQL Server CLI tools (`sqlcmd` & `bcp`)** (installed with SQL Server — no Python needed!).

---

## Steps to Run on Your PC

### Step 1: Extract the Zip
1. Right-click **`BO1_Team_Handover.zip`** -> **Extract All...** into a folder on your PC (e.g., `C:\Users\YourName\Desktop\BO1_Dashboard\`).
2. Keep `BO1_Dashboardv2.pbip`, `BO1_Dashboardv2.Report`, and `BO1_Dashboardv2.SemanticModel` together in the same folder.

### Step 2: Load the BO1 Tables Into Your `DW_RoadSafety` Database
*(Since `ETL-MASTER-master` does not create the BO1 ML tables, run this once on your PC. It adds only the 3 separate `dbo.ML_BO1_*` tables and does **not** touch any existing `Fact_*` or `Dim_*` tables.)*

- **Easiest way:** Double-click **`SETUP_ML_TABLES.bat`** inside the extracted folder and wait until it prints `[OK] BO1 ML tables loaded into DW_RoadSafety`.
- **Or in PowerShell** inside the extracted folder:
  ```powershell
  .\load_ml_tables_dw_roadsafety.ps1
  ```
  *(If your SQL Server uses a named instance like `.\SQLEXPRESS`, run: `.\load_ml_tables_dw_roadsafety.ps1 -ServerInstance ".\SQLEXPRESS"` instead.)*
- Wait a few seconds until you see `503437 / 503437 / 503437` matched collisions.

> **Note:** On the shared validation PC where `ML_BO1_*` tables are already loaded in `DW_RoadSafety`, you can skip Step 2.

### Step 3: Open & Refresh in Power BI Desktop
1. Double-click **`BO1_Dashboardv2.pbip`**.
2. In Power BI Desktop, click **Refresh** on the **Home** tab.
   - *(If your SQL Server uses a named instance instead of `localhost`, first go to **Transform data -> Data source settings -> Change Source** and set your server name, then click **Refresh**.)*
   - *(If asked for credentials, select **Windows -> Use my current credentials -> Connect**, Privacy Level: **Organizational**.)*
3. Once loaded, all **4 pages** (`1. Overview & Headlines`, `2. When (Temporal)`, `3. Conditions (Environmental)`, `4. Who (Demographics)`) will display and filter normally.

---

## If Anything Goes Wrong
- **Table missing / Refresh error:** Make sure Step 2 (`.\load_ml_tables_dw_roadsafety.ps1`) ran without errors and `DW_RoadSafety` already has your `ETL-MASTER-master` tables loaded.
- **Script blocked by PowerShell execution policy:** Run:
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\load_ml_tables_dw_roadsafety.ps1
  ```
- **Visuals show old cached data after an update:** Close Power BI Desktop **without saving**, delete `BO1_Dashboardv2.SemanticModel\.pbi\cache.abf` (if present), reopen `BO1_Dashboardv2.pbip`, and click **Refresh**.
