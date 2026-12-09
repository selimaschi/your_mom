@echo off
setlocal
set "PS1=%~dp0load_ml_tables_dw_roadsafety.ps1"
if not exist "%PS1%" (
    echo.
    echo [ERROR] load_ml_tables_dw_roadsafety.ps1 not found next to this file.
    echo You probably ran the .bat from inside the zip. Right-click the zip, choose "Extract All...",
    echo then run SETUP_ML_TABLES.bat from the extracted folder.
    if "%~1" NEQ "--nopause" pause
    exit /b 1
)
if not exist "%~dp0ml_exports\bo1_crash_scenarios.csv" (
    echo.
    echo [ERROR] ml_exports folder not found. Extract the whole zip first ^(Extract All...^).
    if "%~1" NEQ "--nopause" pause
    exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%PS1%"
if errorlevel 1 (
    echo.
    echo [ERROR] Failed to load BO1 ML tables. Check that SQL Server is running and DW_RoadSafety exists.
    if "%~1" NEQ "--nopause" pause
    exit /b 1
)
echo.
echo [OK] BO1 ML tables loaded into DW_RoadSafety. You can now open RoadSafety_Integration.pbip and click Refresh.
if "%~1" NEQ "--nopause" pause
