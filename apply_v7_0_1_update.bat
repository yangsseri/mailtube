@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo [ERROR] .venv not found. Run install_offline.bat first.
  exit /b 1
)
call .venv\Scripts\activate.bat
python -m pip install --no-index --find-links wheels -e .
if errorlevel 1 exit /b 1
python search_service\manage.py collectstatic --noinput
if errorlevel 1 exit /b 1
python search_service\manage.py check
if errorlevel 1 exit /b 1
echo [OK] MailTube V7.0.1 update complete.
endlocal
