# BO3 - Anticipate road risk

Power BI report for **BO3 only**: severity trends and future collision/KSI risk.

## BO3 objective

Authorities should be able to understand historical severity and collision trends, identify high-risk conditions and time patterns, and plan resources and campaigns in advance using monthly forecasts.

Success criterion:
- Forecast monthly collisions and KSI.
- Validate forecast error with MAPE.
- MAPE below 10% is a proposal to validate on the available history.

## Scope

Do not include BO1, BO2, BO4 or BO5 visuals.
Do not include a regional drill-down page.

The report contains exactly five pages:
1. Overview
2. Severity trends
3. Collision trends and drivers
4. Forecast
5. Year-over-Year Analysis

## Data model

Use the existing BO3 semantic model:
- Fact_Collision
- Fact_Casualty
- Dim_Date
- Dim_Time
- Dim_Conditions
- Dim_Road
- Dim_Location
- Dim_Severity

Core BO3 calculations:
- Adjusted KSI = fatalities + serious casualties using `casualty_adjusted_severity_serious`
- Severity Rate = Adjusted KSI / casualties
- Killed or seriously injured year-on-year change
- Collisions year-on-year change

Do not average or interpret `-1`, `9` or Unknown values as real values.

## Report setup

- Canvas: 1920 x 1080.
- Use a clean, consistent presentation theme.
- Use one accent colour for KSI and neutral colours for the rest.
- Add a top title band and clear page titles.
- Do not use plain table or matrix visuals; use charts and cards.
- Sync `Dim_Date[year]` and `Dim_Location[area_type]` slicers across all BO3 pages where appropriate.
- Sort `Dim_Date[month_name]` by month number.
- Sort `Dim_Date[day_name]` by weekday number.
- Keep the report readable and executive-focused.

## Page 1 - Overview

Purpose: give an immediate view of headline road risk.

Create these visuals:
- Card: Fatalities
- Card: Adjusted KSI
- Card: Severity Rate
- Card: KSI YoY %
- Clustered column chart:
  - Axis: `Dim_Date[month_name]`
  - Values: Collisions and Adjusted KSI
- Donut chart:
  - Legend: `Dim_Severity[severity_label]`
  - Values: Casualties
- Card: Night Share
- Card: Wet Road Share
- Card: Casualties per Collision

## Page 2 - Severity trends

Purpose: show where and when severe outcomes occur.

Create these visuals:
- 100% stacked or regular stacked column chart:
  - Axis: `Dim_Date[month_name]`
  - Legend: `Dim_Severity[severity_label]`
  - Values: Casualties
- Line chart:
  - Axis: `Dim_Date[month_name]`
  - Lines: Severity Rate and KSI 3M Moving Avg
- Clustered bar chart:
  - Axis: `Dim_Time[hour]`
  - Values: Adjusted KSI
- Bar chart:
  - Axis: `Dim_Road[road_class_label]`
  - Values: Adjusted KSI

## Page 3 - Collision trends and drivers

Purpose: explain the monthly trend and operating conditions associated with risk.

Create these visuals:
- Line chart:
  - Axis: `Dim_Date[month_name]`
  - Values: Collisions
  - Legend or small multiples: `Dim_Conditions[weather_label]`
- Clustered bar chart:
  - Axis: `Dim_Conditions[light_label]`
  - Values: Collisions and Severity Rate
- Clustered bar chart:
  - Axis: `Dim_Conditions[surface_label]`
  - Values: Severity Rate
- Column chart:
  - Axis: `Dim_Location[area_type]`
  - Values: Adjusted KSI
- Card: Collisions YoY %
- Card: KSI YoY %

The warehouse currently contains 60 monthly periods from 2020 through 2024. Year-on-year cards compare each year with its previous year.

## Page 4 - Forecast

Purpose: present BO3 forecast results for monthly KSI and collisions.

Use the model and forecast logic implemented in `forecast_bo3.py`, not a regional forecast.

The Python workflow:
1. Load monthly KSI and collision totals from the warehouse.
2. Build a complete monthly series.
3. Hold out the latest 12 known months for validation.
4. Use SARIMA with the AIC grid search in `forecast_bo3.py`.
5. Include the COVID dummy for March 2020 through May 2021.
6. Refit on all available monthly observations.
7. Forecast the next 12 months.
8. Calculate 95% forecast intervals.
9. Write results to `dbo.Forecast_Monthly`.

Power BI forecast page visuals:
- Line chart:
  - Axis: Month
  - Actual values
  - Forecast values
  - Lower 95% interval
  - Upper 95% interval
- Card:
  - Forecast KSI for the next 12 months
- Card:
  - Forecast Collisions for the next 12 months
- Card:
  - Hold-out MAPE
- Text box:
  - Model name
  - Forecast horizon
  - Validation statement

MAPE measure:
`AVERAGEX(Forecast_KSI, ABS(actual - forecast) / actual)`

The <10% MAPE threshold is a proposed success criterion; do not present it as guaranteed.

## Page 5 - Year-over-Year Analysis

Purpose: compare current-year performance month-by-month against previous years to track trends and improvement.

Create these visuals:
- Clustered column chart:
  - Axis: `Dim_Date[month_number]`
  - Series: `Dim_Date[year]`
  - Values: Collisions
  - Title: "Collisions by Month - Year Comparison"
- Clustered column chart:
  - Axis: `Dim_Date[month_number]`
  - Series: `Dim_Date[year]`
  - Values: Adjusted KSI
  - Title: "Adjusted KSI by Month - Year Comparison"
- Line chart:
  - Axis: `Dim_Date[month_name]`
  - Values: Collisions vs Same Month LY % and KSI vs Same Month LY %
  - Title: "YoY Change % - Current vs Previous Year"
- Line chart:
  - Axis: `Dim_Date[month_name]`
  - Series: `Dim_Date[year]`
  - Values: Severity Rate
  - Title: "Severity Rate Trend - Year Comparison"

This page enables trend detection and validates whether interventions and campaigns have positive impact over time.

## Data coverage

The warehouse contains 60 monthly periods from 2020 through 2024. This supports a 12-month holdout and 12-month forecast using `forecast_bo3.py`. That horizon is January-December 2025; as of 2026, treat it as historical validation, not a future operational forecast. Refresh with current data before planning. Report measured holdout MAPE rather than implying the <10% target is met.
