# V5 changed files

## Collector
- `src/mailpull/config.py`: remote account DB, company domains, attachment dedup settings.
- `src/mailpull/account_sync.py`: one-time remote account synchronization per run.
- `src/mailpull/parser.py`: thread key, attachment SHA-256 and payload, NUL cleaning.
- `src/mailpull/db.py`: account history, direction/internal classification, thread fields, dedup blobs, audit schema.
- `src/mailpull/puller.py`: account sync before download/parse and `--skip-account-sync`.
- `schema_postgresql.sql`: safe V5 schema creation/upgrade.
- `.env.example`: V5 environment variables.

## Administrator-only web
- `web/mailarchive/models.py`
- `web/mailarchive/views.py`
- `web/mailarchive/urls.py`
- `web/mailarchive/templates/mailarchive/search.html`
- `web/mailarchive/templates/mailarchive/detail.html`
- `web/README_DJANGO.md`

## Tests
- `tests/test_parser.py`
- `tests/test_direction_helpers.py`
