@echo off
setlocal
cd /d "%~dp0search_service"
..\.venv\Scripts\python.exe manage.py collectstatic --noinput
exit /b %ERRORLEVEL%
