@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo [ERROR] .venv not found. Run install_offline.bat first.
  exit /b 1
)
call .venv\Scripts\activate.bat
python -c "from mailpull.config import load_settings; import psycopg, pathlib; s=load_settings(); sql=pathlib.Path('database/migrations/V7_0_001_operations_center.sql').read_text(encoding='utf-8'); conn=psycopg.connect(s.db_dsn); conn.execute(sql); conn.commit(); conn.close(); print('[OK] V7 database migration complete')"
if errorlevel 1 exit /b 1
python -m pip install --no-index --find-links wheels -e .
if errorlevel 1 exit /b 1
python search_service\manage.py collectstatic --noinput
if errorlevel 1 exit /b 1
echo [OK] MailTube V7 update complete.
endlocal
