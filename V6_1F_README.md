# Mail Archive V6.1f - Offline Web Included

V6.1f adds a fully offline-installable Django email search service to V6.

## Included web libraries

- Django 5.1.11
- Waitress 3.0.2
- WhiteNoise 6.9.0
- asgiref and sqlparse dependency wheels
- Existing psycopg binary wheel for PostgreSQL

All required Windows Python 3.11 x64 wheel files are included in `wheels`.
No Internet connection is required during installation.

## Installation order

```cmd
install_offline.bat
install_web_offline.bat
initialize_web.bat
```

`initialize_web.bat` performs Django migrations, collects static files, and asks for an administrator account.

## Start web search service

Console mode for the first test:

```cmd
run_web_console.bat
```

Background/log mode:

```cmd
run_web.bat
```

Default URL:

```text
http://127.0.0.1:8000/
http://127.0.0.1:8000/admin/
```

For remote access, add the server IP or hostname to `DJANGO_ALLOWED_HOSTS` in `.env`.

Example:

```env
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost,10.10.10.20,mailarchive.ksnet.co.kr
MAILSEARCH_PORT=8000
MAILSEARCH_THREADS=8
```

## Automatic startup

Run from an Administrator command prompt:

```cmd
register_web_startup_task.bat
```

This registers `MailArchive_Search_Web` to start one minute after Windows boot under the SYSTEM account.

## Logs

```text
logs\web.log
```

## Security

The search, detail, original EML, and attachment functions require a Django staff account.
Set a unique `DJANGO_SECRET_KEY`. If HTTPS is configured through a reverse proxy, set:

```env
DJANGO_COOKIE_SECURE=true
DJANGO_CSRF_TRUSTED_ORIGINS=https://mailarchive.ksnet.co.kr
```
