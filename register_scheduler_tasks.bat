@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "ROOT=%CD%"

echo Registering MailArchive_Download at 02:00...
schtasks /Create /F /TN "MailArchive_Download" /SC DAILY /ST 02:00 /TR "\"%ROOT%\run_download.bat\"" /RL HIGHEST
if errorlevel 1 exit /b 1

echo Registering MailArchive_Parser at 04:30...
schtasks /Create /F /TN "MailArchive_Parser" /SC DAILY /ST 04:30 /TR "\"%ROOT%\run_parser.bat\"" /RL HIGHEST
if errorlevel 1 exit /b 1

echo Registering MailArchive_Index at 06:30...
schtasks /Create /F /TN "MailArchive_Index" /SC DAILY /ST 06:30 /TR "\"%ROOT%\run_index.bat\"" /RL HIGHEST
if errorlevel 1 exit /b 1

echo Scheduler tasks registered. Configure task service account/password in Task Scheduler if required.
exit /b 0
