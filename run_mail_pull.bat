@echo off
setlocal
cd /d %~dp0

if not exist .venv\Scripts\python.exe (
    echo ERROR: Virtual environment not found.
    echo Run setup_windows.bat first.
    exit /b 1
)

.venv\Scripts\python.exe -m mailpull.puller --env-file .env %*
exit /b %ERRORLEVEL%
