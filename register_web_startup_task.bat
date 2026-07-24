@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "ROOT=%CD%"

echo Registering MailArchive_Search_Web at system startup...
schtasks /Create /F /TN "MailArchive_Search_Web" /SC ONSTART /DELAY 0001:00 /TR "\"%ROOT%\run_web.bat\"" /RU SYSTEM /RL HIGHEST
if errorlevel 1 (
    echo ERROR: Run this file from an Administrator command prompt.
    exit /b 1
)
echo Registered. The web service will start one minute after Windows starts.
exit /b 0
