@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo [MailTube V6.6 R1] Applying application update...

if not exist ".venv\Scripts\python.exe" (
  echo ERROR: .venv\Scripts\python.exe was not found.
  echo Install MailTube first, or copy this package over the existing MailTube folder.
  pause
  exit /b 1
)

.venv\Scripts\python.exe -m pip install --no-index --no-build-isolation --no-deps --force-reinstall .
if errorlevel 1 (
  echo ERROR: MailTube package reinstall failed.
  pause
  exit /b 1
)

.venv\Scripts\python.exe -m compileall -q src search_service web
if errorlevel 1 (
  echo ERROR: Python compile check failed.
  pause
  exit /b 1
)

if exist "search_service\manage.py" (
  .venv\Scripts\python.exe search_service\manage.py check
  if errorlevel 1 (
    echo ERROR: Django configuration check failed.
    pause
    exit /b 1
  )
)

echo.
echo MailTube V6.6 R1 update completed.
echo Restart the Django service, then rerun run_reparse.bat.
pause
endlocal
