# v3 to v4 database upgrade

v4 keeps the existing `mail_transfer_manifest` rows and adds parsing/search tables.

Run once:

```bat
psql -h 127.0.0.1 -U mail_archive_test -d mail_archive_test -f schema_postgresql.sql
```

The application also runs the same idempotent schema checks at startup.

Date meanings:
- `backup_date`: YYYYMMDD source directory date used for collection.
- `sent_at`: RFC Date header in the EML; sender-declared sending time.
- `received_at`: timestamp from the topmost valid Received header; arrival time at the final mail system.

Search should use `sent_at` or `received_at`, not `downloaded_at`. `downloaded_at` is only the backup execution time.
