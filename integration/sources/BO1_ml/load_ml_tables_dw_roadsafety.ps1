param(
    [string]$ServerInstance = "localhost",
    [string]$Database = "DW_RoadSafety"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$SqlFile = Join-Path $Root "sql\create_ml_tables.sql"
$CsvArch = Join-Path $Root "ml_exports\bo1_network_archetypes.csv"
$CsvScen = Join-Path $Root "ml_exports\bo1_crash_scenarios.csv"
$CsvSumm = Join-Path $Root "ml_exports\bo1_unsupervised_summary.csv"

foreach ($f in @($SqlFile, $CsvArch, $CsvScen, $CsvSumm)) {
    if (-not (Test-Path $f)) {
        throw "Missing required file: $f"
    }
}

Write-Host "[1/3] Creating 3 isolated BO1 ML tables in [$ServerInstance].[$Database]..." -ForegroundColor Cyan
sqlcmd -S $ServerInstance -d $Database -E -i $SqlFile
if ($LASTEXITCODE -ne 0) { throw "sqlcmd failed creating ML_BO1_* tables." }

Write-Host "[2/3] Bulk-loading CSV exports via bcp..." -ForegroundColor Cyan
$loads = @(
    @{ Table = "dbo.ML_BO1_Network_Archetype"; Path = $CsvArch },
    @{ Table = "dbo.ML_BO1_Crash_Scenario";    Path = $CsvScen },
    @{ Table = "dbo.ML_BO1_Model_Summary";     Path = $CsvSumm }
)
foreach ($item in $loads) {
    Write-Host "  Loading $($item.Table)..."
    bcp $item.Table in $item.Path -c -t "`t" -r "`n" -F 2 -T -S $ServerInstance -d $Database | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "bcp failed loading $($item.Table)." }
}

Write-Host "[3/3] Verifying row counts and Fact_Collision join coverage in [$Database]..." -ForegroundColor Cyan
$verifySql = @"
SET NOCOUNT ON;
SELECT 'ML_BO1_Network_Archetype' AS [Table], COUNT_BIG(*) AS [Rows] FROM dbo.ML_BO1_Network_Archetype
UNION ALL
SELECT 'ML_BO1_Crash_Scenario', COUNT_BIG(*) FROM dbo.ML_BO1_Crash_Scenario
UNION ALL
SELECT 'ML_BO1_Model_Summary', COUNT_BIG(*) FROM dbo.ML_BO1_Model_Summary;

SELECT
    COUNT_BIG(*) AS Total_Collisions_In_DW,
    COUNT_BIG(s.collision_index) AS Matched_Scenarios,
    COUNT_BIG(a.local_authority_highway_current) AS Matched_Archetypes
FROM dbo.Fact_Collision f
INNER JOIN dbo.Dim_Location l ON f.location_key = l.location_key
LEFT JOIN dbo.ML_BO1_Crash_Scenario s ON f.collision_index = s.collision_index
LEFT JOIN dbo.ML_BO1_Network_Archetype a ON l.local_authority_highway_current = a.local_authority_highway_current;
"@
sqlcmd -S $ServerInstance -d $Database -E -W -Q $verifySql
Write-Host "Done. You can now open RoadSafety_Integration.pbip in Power BI Desktop and click Refresh." -ForegroundColor Green
