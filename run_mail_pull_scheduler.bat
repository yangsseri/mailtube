@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if not exist "logs" mkdir "logs"
if not exist ".venv\Scripts\python.exe" (
    echo %DATE% %TIME% ERROR: Virtual environment not found.>> "logs\scheduler_error.log"
    exit /b 1
)

rem Prevent overlapping executions using a simple lock directory.
mkdir ".runlock" 2>nul
if errorlevel 1 (
    echo %DATE% %TIME% SKIP: Another process may already be running.>> "logs\mail_pull_scheduler.log"
    exit /b 0
)

.venv\Scripts\python.exe -m mailpull.puller --env-file "%CD%\.env" %* >> "logs\mail_pull_scheduler.log" 2>&1
set RC=%ERRORLEVEL%
rmdir ".runlock" 2>nul
exit /b %RC%
