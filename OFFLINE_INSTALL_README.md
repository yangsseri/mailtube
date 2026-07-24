# Windows Offline Installation Guide

## Supported environment

- Windows 10/11 or Windows Server 2019/2022, 64-bit
- Python 3.11 x64
- No Internet connection is required after this ZIP is copied to the target server
- Remote source server: Linux SFTP
- Local target directory example: `D:/mdata`

## Important prerequisite

This package includes all Python dependency wheels for **CPython 3.11 64-bit Windows**, but it does not include the Python installer itself.

On an Internet-connected PC, download the official Python 3.11 x64 installer and transfer it with this ZIP if Python is not already installed on the offline server.

During Python installation, enable:

- `Install launcher for all users`
- `Add python.exe to PATH`

Confirm:

```bat
py -3.11 --version
```

## Offline installation

1. Extract the ZIP, for example:

```text
C:\mail_archive_pull_password_offline
```

2. Run:

```bat
install_offline.bat
```

The installer:

- creates `.venv`
- installs packages only from `wheels\`
- does not contact PyPI or the Internet
- installs the local project
- creates `.env` from `.env.example`

3. Edit `.env`.

Example:

```env
SFTP_HOST=10.0.0.10
SFTP_PORT=22
SFTP_USER=sysadm
SFTP_PASSWORD=change-me
SFTP_HOST_KEY_POLICY=auto_add

REMOTE_BASE_DIR=/mdata/10
FTP_TARGET_DIR=D:/mdata

TRANSFER_DATE_OFFSET_DAYS=1
STABILITY_WAIT_SECONDS=5
MAX_FILES_PER_RUN=0
SLEEP_BETWEEN_FILES=0.2

DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=mail_archive_test
DB_USER=mail_archive_test
DB_PASSWORD=change-me
```

4. Run unit tests:

```bat
run_tests.bat
```

5. Test a limited pull by setting:

```env
MAX_FILES_PER_RUN=10
```

Then run:

```bat
run_mail_pull.bat
```

Specific date:

```bat
run_mail_pull.bat --date 20260712
```

## Windows Task Scheduler

Use:

```text
Program/script: C:\Windows\System32\cmd.exe
Arguments: /c C:\mail_archive_pull_password_offline\run_mail_pull_scheduler.bat
Start in: C:\mail_archive_pull_password_offline
```

Recommended settings:

- Run whether user is logged on or not
- Do not start a new instance if the task is already running
- Retry on failure
- Use a dedicated Windows service account

## Included wheel target

The `wheels` directory is built for Python 3.11 x64 Windows. Do not use it with Python 3.10, 3.12, 32-bit Python, or Linux.
