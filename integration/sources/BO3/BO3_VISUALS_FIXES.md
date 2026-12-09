# BO3 Power BI Report - Page 5 Visual Fixes

## Issues Found and Fixed

### Problem
The two new visuals (v1collisions and v2incidents) were displaying error messages:
"Un ou plusieurs champs présentent un problème" (One or more fields present a problem)

### Root Causes
1. **Visual 1 (Collisions by Month)**: Used `month_number` field which doesn't exist. The correct field is `month_name` from Dim_Date table.
2. **Visual 2 (Incidents by Region)**: 
   - Referenced non-existent `Dim_Region` table. The correct table is `Dim_Location`.
   - Referenced non-existent `Incidents` measure. The correct measure is `Collisions`.
   - Used wrong field name for region - should use `police_force_name` instead of `region_name`.

### Solutions Applied

#### Visual 1: Collisions by Month - Year Comparison
**Before:**
```json
"Property": "month_number"
"queryRef": "Dim_Date.month_number"
"nativeQueryRef": "month_number"
```

**After:**
```json
"Property": "month_name"
"queryRef": "Dim_Date.month_name"
"nativeQueryRef": "month_name"
```

#### Visual 2: Collisions by Police Force
**Before:**
```json
"Entity": "Dim_Region"
"Property": "region_name"
"Property": "Incidents"
```

**After:**
```json
"Entity": "Dim_Location"
"Property": "police_force_name"
"Property": "Collisions"
```

**Title Updated:**
- Old: "Incidents by Region"
- New: "Collisions by Police Force"

## Verified Data Model
- ✅ Dim_Date contains: date_key, full_date, year, month, day_of_week, month_name, day_name, year_month_sort, year_month, month_start
- ✅ Dim_Location contains: location_key, lsoa_of_accident_location, local_authority_ons_district, local_authority_highway_current, police_force, urban_or_rural_area, area_type, police_force_name
- ✅ Fact_Collision contains measures: Collisions, Casualties, Fatalities, Adjusted KSI, Severity Rate, KSI YoY %, Collisions YoY %, etc.

## Files Updated
```
BO3_pbip/BO3.Report/definition/pages/0e3fc6f4c4464489/visuals/
├── v1collisions/visual.json (FIXED)
└── v2incidents/visual.json (FIXED)
```

## Next Steps
1. ✅ Restart Power BI Desktop to reload the report
2. ✅ Navigate to Page 5 (5 - Year-over-Year Analysis)
3. ✅ Verify both new visuals now load without errors
4. ✅ Check that data displays correctly in both charts

## Expected Results
- **Visual 1**: Clustered column chart showing monthly collision trends for years 2022, 2023, and 2024
- **Visual 2**: Clustered bar chart showing collision counts by UK police force
- Both visuals should have drill-filter interactions enabled with other page visuals
