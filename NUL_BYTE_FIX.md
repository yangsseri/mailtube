# NUL Byte Parsing Fix

## Issue

Some EML files contain embedded NUL characters (`0x00`) in headers or body parts.
PostgreSQL `TEXT` and `TEXT[]` columns cannot store NUL characters, so parsing failed with:

```text
psycopg.DataError: PostgreSQL text fields cannot contain NUL (0x00) bytes
```

## Fix

`src/mailpull/parser.py` now sanitizes every string produced by the EML parser before saving to PostgreSQL.

Sanitized fields include:

- Message-ID
- Subject
- From / To / Cc / Bcc / Reply-To
- In-Reply-To / References
- Text body
- HTML body
- Attachment filename
- Attachment content type
- Attachment content ID

The fix removes only NUL characters and preserves the rest of the text.

## Schema change

No database schema change is required.

## Re-run parse-only

After applying this version, re-run parsing for the date that previously failed:

```cmd
.venv\Scripts\python.exe -m mailpull.puller --env-file .env --date 20260715 --parse-only
```

Rows with `status='parse_failed'` are included in parse candidates and will be retried automatically.
