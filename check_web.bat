@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" exit /b 1
pushd search_service
..\.venv\Scripts\python.exe manage.py check
set RC=%ERRORLEVEL%
popd
exit /b %RC%
