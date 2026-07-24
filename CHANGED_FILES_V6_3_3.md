# Changed files in V6.3.3

- `src/mailpull/sftp_client.py`: one-pass recursive account walk, pruning of unrelated date partitions, SFTP operation timeout/retry, 20-account progress logs.
- `src/mailpull/puller.py`: pre-download pending registration, retry status, download progress logs, no stability double-scan.
- `src/mailpull/config.py`: SFTP timeout/retry and progress settings.
- `src/mailpull/db.py`: `pending`, `retry`, `missing` state handling and `last_seen_at`.
- `schema_postgresql.sql`: manifest schema upgrade for `last_seen_at` and pending default.
- `.env.example`: new V6.3.3 settings.
- `pyproject.toml`: version 0.6.3.3.
- `upgrade_v6_3_3.bat`: one-time schema initialization/upgrade.
- `tests/test_v633_sftp_walk.py`: walk/pruning/progress behavior tests.
