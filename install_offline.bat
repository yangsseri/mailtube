@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "PYTHON_CMD=python"

 echo [1/7] Checking Python 3.11 x64...
where %PYTHON_CMD% >nul 2>&1
if errorlevel 1 (
    echo ERROR: python.exe was not found in PATH.
    exit /b 1
)

%PYTHON_CMD% -c "import sys,struct; raise SystemExit(0 if sys.version_info[:2] == (3,11) and struct.calcsize('P')*8 == 64 else 1)"
if errorlevel 1 (
    echo ERROR: Python 3.11 x64 is required.
    %PYTHON_CMD% --version
    exit /b 1
)

 echo [2/7] Creating virtual environment...
if not exist ".venv\Scripts\python.exe" (
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 exit /b 1
) else (
    echo Virtual environment already exists.
)

 echo [3/7] Installing build tools from local wheels only...
.venv\Scripts\python.exe -m pip install --no-index --find-links "%CD%\wheels" setuptools==83.0.0 wheel==0.47.0 packaging==26.2
if errorlevel 1 exit /b 1

 echo [4/7] Installing runtime dependencies from local wheels only...
.venv\Scripts\python.exe -m pip install --no-index --find-links "%CD%\wheels" -r requirements.txt
if errorlevel 1 exit /b 1

 echo [5/7] Installing test dependencies from local wheels only...
.venv\Scripts\python.exe -m pip install --no-index --find-links "%CD%\wheels" -r requirements-dev.txt
if errorlevel 1 exit /b 1

 echo [6/7] Installing this project without Internet access...
.venv\Scripts\python.exe -m pip install --no-index --no-build-isolation --find-links "%CD%\wheels" .
if errorlevel 1 exit /b 1

 echo [7/7] Verifying imports and preparing configuration...
.venv\Scripts\python.exe -c "import paramiko, psycopg, dotenv, boto3, pytest, colorama, typing_extensions, tzdata; print('Dependency verification passed.')"
if errorlevel 1 exit /b 1

if not exist ".env" copy /Y ".env.example" ".env" >nul
if not exist "logs" mkdir "logs"

echo.
echo Offline installation completed successfully.
echo Edit .env before running the program.
echo Test command: run_tests.bat
echo Pull command: run_mail_pull.bat
echo Web install: install_web_offline.bat
exit /b 0
