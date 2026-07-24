@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo ERROR: .venv not found. Run install_offline.bat first.
  exit /b 1
)
echo [1/2] Applying V6.3.2 database schema...
.venv\Scripts\python.exe -c "from mailpull.config import load_settings; from mailpull.db import ManifestRepository; s=load_settings('.env'); ManifestRepository(s.db_dsn, s.company_domains, s.attachment_store_dir, s.extract_attachments).initialize(); print('Database schema updated.')"
if errorlevel 1 exit /b 1
echo [2/2] Collecting web static files...
pushd search_service
..\.venv\Scripts\python.exe manage.py collectstatic --noinput
set RC=%ERRORLEVEL%
popd
if not "%RC%"=="0" exit /b %RC%
echo V6.3.2 upgrade completed. Restart the web service.
exit /b 0
