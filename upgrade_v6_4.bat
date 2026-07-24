@echo off
setlocal
cd /d "%~dp0"

echo [MailVault V6.4] Applying PostgreSQL audit-log update...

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

"%PYTHON%" "search_service\manage.py" upgrade_v64
if errorlevel 1 (
  echo ERROR: PostgreSQL audit schema update failed.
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
echo MailVault V6.4 upgrade completed.
echo Audit viewer: /audit/ ^(ad1994 or superuser only^)
pause
endlocal
