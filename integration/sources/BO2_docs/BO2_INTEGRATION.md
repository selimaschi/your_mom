# BO2 – How to integrate into RoadSafety_Integration (Power BI)

Source file: `BO2_Dashboard.pbix` (6 pages: BO2 Where, BO2 Deprivation, BO2 Risk Score, BO2 Urban vs Rural, BO2 Neighbourhoods, BO2 Hotspots (DBSCAN)).
Easiest way: open `BO2_Dashboard.pbix` and the integration project side by side, copy each page's visuals (Ctrl+C / Ctrl+V between files works), after creating the measures below in the integration model.

> ⚠️ Check first: my model has some columns that may not exist in the integration model
> (`Dim_Location[local_authority_name]`, `Dim_Location[urban_rural]`, `Dim_Casualty[Deprivation group]`)
> and base measures (`[Casualties]`, `[Fatalities]`, `[Adjusted KSI]`, `[Severity Rate]`, `[National Severity Rate]`, `[Risk Flag]`, `[Risk Color]`).
> Open `BO2_Dashboard.pbix` → Data pane → click each one to copy its exact formula from the formula bar.

## 1. ML step (DBSCAN)
1. Edit `SERVER` in `sources/BO2_ml/run_dbscan.bat` (e.g. `SELIM`), then double-click it.
2. It writes `dbo.ML_BO2_Hotspots` and `dbo.ML_BO2_Hotspot_Points` into `DW_RoadSafety`.
3. Power BI → Get data → SQL Server → `DW_RoadSafety` → tick both tables → Load.

## 2. Relationships (Model view, all many-to-one, single direction)
| From | To |
|---|---|
| `ML_BO2_Hotspot_Points[hotspot_id]` | `ML_BO2_Hotspots[hotspot_id]` |
| `ML_BO2_Hotspot_Points[location_key]` | `Dim_Location[location_key]` |
| `ML_BO2_Hotspot_Points[time_key]` | `Dim_Time[time_key]` (so the Year slicer works) |

Data category: `ML_BO2_Hotspots[centroid_lat]` = Latitude, `[centroid_lon]` = Longitude (Don't summarize in the map).

## 3. Parameter (trigger)
Modeling → New parameter → Numeric range: name **Min Hotspot KSI**, min 1, max 50, increment 1, default 5, add slicer.
(creates the measure `[Min Hotspot KSI Value]`)

## 4. Calculated column (Dim_Location)
```DAX
Neighbourhood = IF ( Dim_Location[lsoa_of_accident_location] = "-1", "Unknown",
    Dim_Location[local_authority_name] & " (" & Dim_Location[lsoa_of_accident_location] & ")" )
```

## 5. Measures
### Hotspots (table ML_BO2_Hotspot_Points)
```DAX
Hotspot KSI = COUNTROWS ( ML_BO2_Hotspot_Points )
Hotspot Deaths = SUM ( ML_BO2_Hotspot_Points[is_fatal] )
Hotspot KSI Shown = VAR v = [Hotspot KSI] RETURN IF ( v >= [Min Hotspot KSI Value], v )
Hotspot Area = VAR k = SELECTEDVALUE ( ML_BO2_Hotspots[main_location_key] )
    RETURN IF ( NOT ISBLANK ( k ), LOOKUPVALUE ( Dim_Location[local_authority_name], Dim_Location[location_key], k ) )
Hotspots Shown = COUNTROWS ( FILTER ( VALUES ( ML_BO2_Hotspots[hotspot_id] ), [Hotspot KSI] >= [Min Hotspot KSI Value] ) ) + 0

Story Hotspots =
VAR thr = [Min Hotspot KSI Value]
VAR H = FILTER ( VALUES ( ML_BO2_Hotspots[hotspot_id] ), [Hotspot KSI] >= thr )
VAR n = COUNTROWS ( H )
VAR ksi = SUMX ( H, [Hotspot KSI] )
VAR deaths = SUMX ( H, [Hotspot Deaths] )
VAR T = TOPN ( 1, H, [Hotspot KSI] )
VAR hid = MAXX ( T, ML_BO2_Hotspots[hotspot_id] )
VAR topk = MAXX ( T, [Hotspot KSI] )
VAR area = CALCULATE ( [Hotspot Area], ML_BO2_Hotspots[hotspot_id] = hid )
VAR rad = CALCULATE ( MAX ( ML_BO2_Hotspots[radius_m] ), ML_BO2_Hotspots[hotspot_id] = hid )
RETURN IF ( n = 0,
    "No hotspot reaches " & thr & " serious collisions for this selection: lower the minimum on the slider.",
    "DBSCAN found " & FORMAT ( n, "0" ) & " black spots with at least " & thr & " serious collisions (killed or seriously injured), "
    & FORMAT ( ksi, "#,0" ) & " collisions in total, " & FORMAT ( deaths + 0, "0" ) & " fatal. The worst is Hotspot " & hid & " in " & area
    & ": " & FORMAT ( topk, "0" ) & " serious collisions within " & FORMAT ( rad, "0" ) & " m. Fixing one junction there protects many people at once." )
```

### Other BO2 pages (table Fact_Casualty)
```DAX
Risk Score =
VAR T = FILTER ( ALL ( Dim_Location[local_authority_name] ), [Casualties] >= 50 )
VAR minK = MINX ( T, [Adjusted KSI] )  VAR maxK = MAXX ( T, [Adjusted KSI] )
VAR minS = MINX ( T, [Severity Rate] ) VAR maxS = MAXX ( T, [Severity Rate] )
RETURN IF ( [Casualties] >= 50,
    100 * ( 0.5 * DIVIDE ( [Adjusted KSI] - minK, maxK - minK ) + 0.5 * DIVIDE ( [Severity Rate] - minS, maxS - minS ) ) )

KSI Known LSOA = IF ( SELECTEDVALUE ( Dim_Location[lsoa_of_accident_location] ) = "-1", BLANK (), [Adjusted KSI] )

Story Where =
VAR T = TOPN ( 1, VALUES ( Dim_Location[local_authority_name] ), [Adjusted KSI] )
VAR la = MAXX ( T, Dim_Location[local_authority_name] )
VAR k = MAXX ( T, [Adjusted KSI] )
VAR top10 = SUMX ( TOPN ( 10, VALUES ( Dim_Location[local_authority_name] ), [Adjusted KSI] ), [Adjusted KSI] )
VAR sh = DIVIDE ( top10, [Adjusted KSI] )
RETURN "Over the selected period, " & FORMAT ( [Adjusted KSI], "#,0" ) & " people were killed or seriously injured on British roads, including "
    & FORMAT ( [Fatalities], "#,0" ) & " deaths. " & la & " has the most (" & FORMAT ( k, "#,0" ) & "). The 10 worst local authorities account for "
    & FORMAT ( sh, "0%" ) & " of the total" & IF ( sh >= 0.25, ", so a few areas concentrate a large part of the harm.",
    ": harm is spread across the whole country, so a ranked list of areas is needed to decide where to act first." )

Story Risk =
VAR T = TOPN ( 1, FILTER ( VALUES ( Dim_Location[local_authority_name] ), NOT ISBLANK ( [Risk Score] ) ), [Risk Score] )
VAR la = MAXX ( T, Dim_Location[local_authority_name] )
VAR s = MAXX ( T, [Risk Score] )
VAR nHigh = COUNTROWS ( FILTER ( VALUES ( Dim_Location[local_authority_name] ), [Risk Score] >= 50 ) )
VAR nAbove = COUNTROWS ( FILTER ( VALUES ( Dim_Location[local_authority_name] ), [Casualties] >= 50 && [Severity Rate] > [National Severity Rate] ) )
RETURN la & " is the highest-risk local authority (score " & FORMAT ( s, "0.0" ) & " / 100). " & FORMAT ( nHigh, "0" )
    & " local authorities score 50 or more: this is where road improvements save the most lives. " & FORMAT ( nAbove, "0" )
    & " local authorities have a severity rate above the national average of " & FORMAT ( [National Severity Rate], "0.0%" )
    & " (areas with fewer than 50 casualties are left out)."

Story Deprivation =
VAR most = CALCULATE ( [Severity Rate], Dim_Casualty[Deprivation group] = "1-3 Most deprived" )
VAR least = CALCULATE ( [Severity Rate], Dim_Casualty[Deprivation group] = "8-10 Least deprived" )
VAR kMost = CALCULATE ( [Adjusted KSI], Dim_Casualty[Deprivation group] = "1-3 Most deprived" )
VAR kKnown = CALCULATE ( [Adjusted KSI], Dim_Casualty[Deprivation group] IN { "1-3 Most deprived", "4-7 Middle", "8-10 Least deprived" } )
RETURN "People living in the 30% most deprived areas make up " & FORMAT ( DIVIDE ( kMost, kKnown ), "0%" )
    & " of those killed or seriously injured (where deprivation is known), against a fair share of 30%. Their severity rate is "
    & FORMAT ( most, "0.0%" ) & ", against " & FORMAT ( least, "0.0%" ) & " for the least deprived. "
    & IF ( DIVIDE ( kMost, kKnown ) > 0.3, "Deprived communities are over-represented among serious casualties, so targeted investment there is justified.",
    "Deprived communities are not over-represented among serious casualties." )

Story Urban Rural =
VAR r = CALCULATE ( [Severity Rate], Dim_Location[urban_rural] = "Rural" )
VAR u = CALCULATE ( [Severity Rate], Dim_Location[urban_rural] = "Urban" )
VAR kr = CALCULATE ( [Adjusted KSI], Dim_Location[urban_rural] = "Rural" )
VAR cr = CALCULATE ( [Casualties], Dim_Location[urban_rural] = "Rural" )
RETURN "Rural areas account for " & FORMAT ( DIVIDE ( kr, [Adjusted KSI] ), "0%" ) & " of people killed or seriously injured, but only "
    & FORMAT ( DIVIDE ( cr, [Casualties] ), "0%" ) & " of all casualties. A casualty in a rural area has a " & FORMAT ( r, "0.0%" )
    & " chance of being killed or seriously injured, against " & FORMAT ( u, "0.0%" ) & " in urban areas"
    & IF ( r > u, ": rural crashes are " & FORMAT ( DIVIDE ( r, u ), "0.0" ) & " times more likely to be severe.", "." )

Story Neighbourhoods =
VAR L = FILTER ( VALUES ( Dim_Location[lsoa_of_accident_location] ), Dim_Location[lsoa_of_accident_location] <> "-1" && [Casualties] > 0 )
VAR T = TOPN ( 1, L, [Adjusted KSI] )
VAR code = MAXX ( T, Dim_Location[lsoa_of_accident_location] )
VAR k = MAXX ( T, [Adjusted KSI] )
VAR la = CALCULATE ( MAX ( Dim_Location[local_authority_name] ), Dim_Location[lsoa_of_accident_location] = code )
VAR top20 = SUMX ( TOPN ( 20, L, [Adjusted KSI] ), [Adjusted KSI] )
RETURN "Out of " & FORMAT ( COUNTROWS ( L ), "#,0" ) & " neighbourhoods (LSOAs) with casualties, the most dangerous is " & code & " in " & la
    & ", with " & FORMAT ( k, "#,0" ) & " people killed or seriously injured. The 20 worst neighbourhoods together total "
    & FORMAT ( top20, "#,0" ) & ": fixing a few precise places is a fast way to save lives."
```

## 6. Story boxes
Each page: Text box "Key insight" (bold title) → **+ Value** → choose the page's Story measure. White background, green border.
