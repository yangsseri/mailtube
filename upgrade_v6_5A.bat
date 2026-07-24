@echo off
setlocal
cd /d "%~dp0"

echo [MailTube V6.5A] Applying PostgreSQL inline-image schema update...

if not exist ".env" (
  echo ERROR: .env file was not found.
  echo Copy your existing V6.4.1 .env file into this folder first.
  pause
  exit /b 1
)

if not exist "search_service\manage.py" (
  echo ERROR: search_service\manage.py was not found.
  echo Run this file from the package root directory.
  pause
  exit /b 1
)

if exist ".venv\Scripts\python.exe" (
  set "PYTHON=.venv\Scripts\python.exe"
) else (
  set "PYTHON=python"
)

"%PYTHON%" "search_service\manage.py" upgrade_v65a
if errorlevel 1 (
  echo ERROR: PostgreSQL V6.5A schema update failed.
  echo Check DB_HOST, DB_PORT, DB_NAME, DB_USER, and DB_PASSWORD in .env.
  pause
  exit /b 1
)

"%PYTHON%" "search_service\manage.py" check
if errorlevel 1 (
  echo ERROR: Django configuration check failed.
  pause
  exit /b 1
)

echo.
echo MailTube V6.5A upgrade completed.
pause
endlocal
