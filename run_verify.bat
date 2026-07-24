@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (echo Usage: run_verify.bat YYYYMMDD & exit /b 2)
if not exist logs mkdir logs
.venv\Scripts\python.exe -m mailpull.puller --env-file .env --mode verify --date %1 --log-file logs\verify_%1.log
exit /b %errorlevel%
