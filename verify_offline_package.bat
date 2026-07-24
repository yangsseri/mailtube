@echo off
setlocal
cd /d "%~dp0"
if not exist wheels (
    echo ERROR: wheels directory is missing.
    exit /b 1
)
for %%F in (requirements.txt pyproject.toml install_offline.bat run_mail_pull.bat) do (
    if not exist "%%F" (
        echo ERROR: Missing %%F
        exit /b 1
    )
)
echo Package structure check passed.
exit /b 0
