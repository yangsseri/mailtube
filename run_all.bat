@echo off
setlocal
cd /d "%~dp0"
if not exist logs mkdir logs
.venv\Scripts\python.exe -m mailpull.puller --env-file "%CD%\.env" --mode all %* >> "logs\all.log" 2>&1
exit /b %ERRORLEVEL%
