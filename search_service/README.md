# V6.1f Django email search unit service

This directory is an administrator-only search service separated from download and parsing jobs.

Functions:

- `/admin/`: administrator account management
- `/`: email search
- message detail
- original EML download
- attachment download
- audit logging

The package includes Django 5.1.11, Waitress, WhiteNoise and dependencies as offline wheels.
Use the batch files in the project root:

```cmd
install_web_offline.bat
initialize_web.bat
run_web_console.bat
```
