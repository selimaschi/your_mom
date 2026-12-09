# BO3 Power BI Report - Page 5 Visual Updates

## Summary
Successfully created two new visuals on Page 5 (Year-over-Year Analysis) of the BO3 Power BI report.

## Visuals Created

### 1. Collisions by Month - Year Comparison
- **Visual ID**: `v1collisions`
- **Type**: Clustered Column Chart
- **Position**: x=24, y=25 (Top-left)
- **Size**: 940x300 pixels
- **Data**:
  - Category: Month Number (from Dim_Date)
  - Series: Year (2022, 2023, 2024)
  - Values: Collision Count
- **Colors**:
  - 2024: #2E5984 (Dark Blue)
  - 2023: #7CB9E8 (Medium Blue)
  - 2022: #B8D4E8 (Light Blue)

### 2. Incidents by Region
- **Visual ID**: `v2incidents`
- **Type**: Clustered Bar Chart
- **Position**: x=980, y=25 (Top-right)
- **Size**: 940x300 pixels
- **Data**:
  - Category: Region Name (from Dim_Region)
  - Values: Incident Count
- **Color**: #2E5984 (Dark Blue)

## Files Created
```
BO3_pbip/
  BO3.Report/
    definition/
      pages/
        0e3fc6f4c4464489/
          visuals/
            v1collisions/
              visual.json (5,644 bytes)
            v2incidents/
              visual.json (4,295 bytes)
```

## Configuration Details
- Both visuals use the standard Power BI visual container schema version 2.15.0
- Styling includes white background, rounded borders (8px), and consistent BO3 theme colors
- Both visuals have drill-filter enabled to interact with other page visuals
- Font size for titles: 14pt, bold, dark color (#273244)

## Next Steps
1. Open the BO3.pbip project in Power BI Desktop
2. Navigate to Page 5 (5 - Year-over-Year Analysis)
3. The two new visuals should appear automatically in the top row
4. Test the drill-filter interactions with other visuals on the page
5. Adjust positions if needed using Power BI's visual layout tools

## Notes
- The visuals follow the same design pattern as existing visuals on the page
- Data queries reference the Dim_Date, Dim_Region, and Fact_Collision tables
- All styling matches the custom BO3 theme applied to the report
