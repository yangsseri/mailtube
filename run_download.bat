@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if not exist "logs" mkdir "logs"

rem Duplicate execution is controlled by a PostgreSQL advisory lock in mailpull.puller.
rem Exit code 10 means another download/all job currently owns the DB lock.
.venv\Scripts\python.exe -m mailpull.puller --env-file "%CD%\.env" --mode download %* >> "logs\download.log" 2>&1
set "RC=%ERRORLEVEL%"

if "%RC%"=="10" (
    echo %DATE% %TIME% WARN Download skipped because another run is active.>> "logs\download.log"
)

exit /b %RC%
