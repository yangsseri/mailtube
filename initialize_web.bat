@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo ERROR: Run install_offline.bat first.
    exit /b 1
)

pushd search_service
 echo [1/3] Applying Django auth/admin/session migrations...
..\.venv\Scripts\python.exe manage.py migrate
if errorlevel 1 (popd & exit /b 1)

 echo [2/3] Collecting static files...
..\.venv\Scripts\python.exe manage.py collectstatic --noinput
if errorlevel 1 (popd & exit /b 1)

 echo [3/3] Create an administrator account.
..\.venv\Scripts\python.exe manage.py createsuperuser
set RC=%ERRORLEVEL%
popd
exit /b %RC%
