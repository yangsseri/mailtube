@echo off
setlocal
cd /d "%~dp0"

echo [V6.3.5] Applying From / To display update...

if not exist "search_service\manage.py" (
  echo ERROR: search_service\manage.py was not found.
  echo Run this file from the package root directory.
  pause
  exit /b 1
)

if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" "search_service\manage.py" check
) else (
  python "search_service\manage.py" check
)

if errorlevel 1 (
  echo ERROR: Django configuration check failed.
  pause
  exit /b 1
)

echo V6.3.5 upgrade completed.
echo No database migration or mail reparse is required.
pause
endlocal
