@echo off
cd /d "%~dp0"
rem === Placez le guide DfT (.xlsx) dans ce dossier, puis double-cliquez sur ce fichier ===
set SERVER=localhost
set DATABASE=SA_RoadSafety
set XLSX=
for %%f in (*.xlsx) do set XLSX=%%f
if "%XLSX%"=="" (echo Aucun fichier .xlsx dans ce dossier. Telechargez le "Open dataset data guide" du DfT et placez-le ici. & pause & exit /b)
echo === Chargement de Ref_Codes depuis "%XLSX%" vers %SERVER%.%DATABASE% ===
set PY=python
where python >nul 2>nul || set PY=py
%PY% -m pip install --only-binary=:all: pandas openpyxl sqlalchemy pyodbc
if errorlevel 1 (echo === INSTALL FAILED === & pause & exit /b)
%PY% -u load_ref_codes.py --xlsx "%XLSX%" --server "%SERVER%" --database "%DATABASE%"
if errorlevel 1 %PY% -u load_ref_codes.py --xlsx "%XLSX%" --server "%SERVER%" --database "%DATABASE%" --driver "ODBC Driver 18 for SQL Server"
echo === Termine ===
pause
