@echo off
setlocal
cd /d "%~dp0"

echo [V6.3.4] Applying closed-network HTML rendering update...

if not exist ".venv\Scripts\python.exe" (
  echo ERROR: .venv\Scripts\python.exe not found.
  echo Run install_web_offline.bat first.
  exit /b 1
)

rem No DB schema change is required.
".venv\Scripts\python.exe" search_service\manage.py collectstatic --noinput
if errorlevel 1 (
  echo ERROR: collectstatic failed.
  exit /b 1
)

echo.
echo V6.3.4 upgrade completed.
echo Restart run_web.bat and refresh the browser with Ctrl+F5.
exit /b 0
