@echo off
schtasks /Delete /F /TN "MailArchive_Search_Web"
exit /b %ERRORLEVEL%
