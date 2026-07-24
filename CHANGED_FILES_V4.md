# Changed files in v4

- `src/mailpull/parser.py` (new): RFC/MIME EML parser.
- `src/mailpull/search.py` (new): command-line metadata search.
- `src/mailpull/db.py`: metadata/attachment tables, schema migration, parse state methods.
- `src/mailpull/puller.py`: parser integration, parse-only mode, corrected run/DB summaries.
- `src/mailpull/config.py`: `MAX_PARSE_FILES_PER_RUN`.
- `schema_postgresql.sql`: v3-to-v4 migration.
- `.env.example`: parser limit setting.
- `pyproject.toml`: v0.4.0 and `mail-search` command.
- `tests/test_parser.py` (new): EML date/address/attachment parser tests.
