# V6.1f changed files

Added:

- `requirements-web.txt`
- `install_web_offline.bat`
- `initialize_web.bat`
- `run_web.bat`
- `run_web_console.bat`
- `register_web_startup_task.bat`
- `unregister_web_startup_task.bat`
- `check_web.bat`
- `V6_1F_README.md`
- Django, Waitress, WhiteNoise, asgiref, and sqlparse wheel files

Modified:

- `search_service/mailsearch_service/settings.py`
  - loads root `.env`
  - WhiteNoise static-file support
  - production static root
  - configurable PostgreSQL connection persistence
  - configurable trusted origins and secure cookies
- `.env.example`
- `install_offline.bat`
