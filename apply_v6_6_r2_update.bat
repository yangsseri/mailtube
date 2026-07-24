@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (echo ERROR: .venv not found & exit /b 2)
.venv\Scripts\python.exe -m pip install --no-index --find-links wheels --force-reinstall .
if errorlevel 1 exit /b %errorlevel%
echo V6.6 R2 installed. Database migration is applied automatically on the next run.
