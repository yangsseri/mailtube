# PostgreSQL schema upgrade

The previous PostgreSQL table remains compatible, but v3 adds three columns:

- `retry_count integer not null default 0`
- `missing_at timestamptz`
- `last_attempt_at timestamptz`

The program runs `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` automatically at startup.
For controlled production deployment, run this manually first:

```bat
psql -h 127.0.0.1 -U mail_archive_test -d mail_archive_test -f schema_postgresql.sql
```

No existing rows are deleted or rewritten. The original unique constraint on
`(source_host, remote_path, remote_size, remote_mtime)` is retained.
