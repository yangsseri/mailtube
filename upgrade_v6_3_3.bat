@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: .venv\Scripts\python.exe not found.
    exit /b 2
)
if not exist ".env" (
    echo ERROR: .env not found.
    exit /b 3
)

set "PYTHONPATH=%CD%\src"
.venv\Scripts\python.exe -c "from mailpull.config import load_settings; from mailpull.db import ManifestRepository; s=load_settings(r'%CD%\.env'); r=ManifestRepository(s.db_dsn,s.company_domains,s.attachment_store_dir,s.extract_attachments); r.initialize(); print('V6.3.3 schema upgrade complete')"
exit /b %ERRORLEVEL%
