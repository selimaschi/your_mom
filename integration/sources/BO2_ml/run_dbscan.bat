@echo off
cd /d "%~dp0"
rem === Change SERVER to your SQL Server name (shown in SSMS "Connect") ===
set SERVER=localhost
echo === BO2 DBSCAN hotspots (server %SERVER%) ===
set PY=python
where python >nul 2>nul || set PY=py
%PY% --version || (echo Python is not installed. & pause & exit /b)
%PY% -m pip install --only-binary=:all: pandas numpy scikit-learn sqlalchemy pyodbc
if errorlevel 1 (echo === INSTALL FAILED === & pause & exit /b)
%PY% -u bo2_dbscan.py --server "%SERVER%"
if errorlevel 1 %PY% -u bo2_dbscan.py --server "%SERVER%" --driver "ODBC Driver 18 for SQL Server"
echo === Finished ===
pause
