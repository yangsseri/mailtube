@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: Virtual environment not found.
    echo Run install_offline.bat first.
    exit /b 1
)

if not exist "wheels" (
    echo ERROR: wheels directory not found.
    exit /b 1
)

 echo [1/4] Installing Django web dependencies from local wheels only...
.venv\Scripts\python.exe -m pip install --no-index --find-links "%CD%\wheels" -r requirements-web.txt
if errorlevel 1 exit /b 1

 echo [2/4] Verifying Django, Waitress and WhiteNoise...
.venv\Scripts\python.exe -c "import django,waitress,whitenoise; print('Django', django.get_version()); print('Web dependencies verified.')"
if errorlevel 1 exit /b 1

 echo [3/4] Running Django checks...
pushd search_service
..\.venv\Scripts\python.exe manage.py check
if errorlevel 1 (popd & exit /b 1)

 echo [4/4] Collecting static files...
..\.venv\Scripts\python.exe manage.py collectstatic --noinput
if errorlevel 1 (popd & exit /b 1)
popd

if not exist "logs" mkdir "logs"
echo.
echo Web offline installation completed successfully.
echo Next: initialize_web.bat
exit /b 0
