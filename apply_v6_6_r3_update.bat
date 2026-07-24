@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo [MailTube V6.6 R3a] Applying application and database update...

if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] .venv\Scripts\python.exe was not found.
  echo Copy this package over the existing MailTube installation folder first.
  pause
  exit /b 1
)

.venv\Scripts\python.exe -m pip install --no-index --find-links wheels --no-build-isolation --force-reinstall .
if errorlevel 1 (
  echo [ERROR] MailTube package reinstall failed.
  pause
  exit /b 1
)

.venv\Scripts\python.exe -c "from mailpull.config import load_settings; from mailpull.db import ManifestRepository; s=load_settings(r'%CD%\.env'); r=ManifestRepository(s.db_dsn,s.company_domains,s.attachment_store_dir or s.moira_image_store_dir,s.extract_attachments); r.initialize(); print('V6.6 R3a schema update complete')"
if errorlevel 1 (
  echo [ERROR] Database schema update failed.
  pause
  exit /b 1
)

.venv\Scripts\python.exe -m compileall -q src search_service web
if errorlevel 1 (
  echo [ERROR] Python compile check failed.
  pause
  exit /b 1
)

if exist "search_service\manage.py" (
  .venv\Scripts\python.exe search_service\manage.py check
  if errorlevel 1 (
    echo [ERROR] Django configuration check failed.
    pause
    exit /b 1
  )
)

echo.
echo MailTube V6.6 R3a update completed.
echo Hash mismatch is recorded as a warning and parsing continues.
echo Restart the parser and Django web service.
pause
endlocal
