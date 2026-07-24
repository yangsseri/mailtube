@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (
  echo Usage: run_reparse.bat YYYYMMDD
  echo Example: run_reparse.bat 20260719
  exit /b 2
)
if not exist logs mkdir logs
mkdir ".lock_parser" 2>nul || (
  echo Parser is already running.
  echo If no MailTube python process is running, delete .lock_parser and retry.
  exit /b 10
)
set "LOGFILE=%CD%\logs\reparse_%~1.log"
echo ==============================================================
echo MailTube V6.5C reparse started
 echo Date : %~1
 echo Log  : %LOGFILE%
echo Press Ctrl+C to stop. If stopped forcibly, remove .lock_parser.
echo ==============================================================
.venv\Scripts\python.exe -u -m mailpull.puller --env-file "%CD%\.env" --mode parse --date %1 --reparse --log-file "%LOGFILE%" --log-level INFO
set RC=%ERRORLEVEL%
rmdir ".lock_parser" 2>nul
if not "%RC%"=="0" echo Reparse failed. Check %LOGFILE%
exit /b %RC%
