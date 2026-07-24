@echo off
setlocal
cd /d "%~dp0"
if not exist logs mkdir logs
mkdir ".lock_index" 2>nul || exit /b 10
.venv\Scripts\python.exe -m mailpull.puller --env-file "%CD%\.env" --mode index %* >> "logs\index.log" 2>&1
set RC=%ERRORLEVEL%
rmdir ".lock_index" 2>nul
exit /b %RC%
