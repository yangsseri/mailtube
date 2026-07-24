# V6.5A DB upgrade script correction

The first V6.5A DB package incorrectly expected a single `DB_DSN` value.
The original MailTube V6.4.1 project does not use that setting. It uses:

- `DB_HOST`
- `DB_PORT`
- `DB_NAME`
- `DB_USER`
- `DB_PASSWORD`

The corrected `upgrade_v6_5A.bat` now runs a Django management command,
just like `upgrade_v6_4.bat`, and therefore reads the existing `.env`
through `search_service/mailsearch_service/settings.py`.

Run once:

```bat
upgrade_v6_5A.bat
```

No `DB_DSN` entry is required.
