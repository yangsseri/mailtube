@echo off
setlocal
cd /d "%~dp0"
if not exist logs mkdir logs
mkdir ".lock_parser" 2>nul || exit /b 10
.venv\Scripts\python.exe -m mailpull.puller --env-file "%CD%\.env" --mode parse %* >> "logs\parser.log" 2>&1
set RC=%ERRORLEVEL%
rmdir ".lock_parser" 2>nul
exit /b %RC%
