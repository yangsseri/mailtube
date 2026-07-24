@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if not exist "logs" mkdir "logs"
if not exist ".venv\Scripts\python.exe" (
    echo ERROR: Run install_offline.bat and install_web_offline.bat first.
    exit /b 1
)

set "WEB_HOST=0.0.0.0"
set "WEB_PORT=8000"
set "WEB_THREADS=8"
if not "%MAILSEARCH_HOST%"=="" set "WEB_HOST=%MAILSEARCH_HOST%"
if not "%MAILSEARCH_PORT%"=="" set "WEB_PORT=%MAILSEARCH_PORT%"
if not "%MAILSEARCH_THREADS%"=="" set "WEB_THREADS=%MAILSEARCH_THREADS%"

pushd search_service
..\.venv\Scripts\python.exe -m waitress ^
  --host=%WEB_HOST% ^
  --port=%WEB_PORT% ^
  --threads=%WEB_THREADS% ^
  mailsearch_service.wsgi:application >> "..\logs\web.log" 2>&1
set RC=%ERRORLEVEL%
popd
exit /b %RC%
