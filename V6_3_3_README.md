# V6.3.3

V6.3.3 combines the V6.3.2b PostgreSQL advisory lock with a faster, filesystem-driven SFTP collector.

## Collector changes

- PostgreSQL session advisory lock prevents duplicate `all` or `download` execution across multiple PCs.
- The SFTP scan does not use account active/inactive state.
- `/mdata/10` top-level directories are traversed directly.
- Each account directory is walked recursively while unrelated `YYYYMMDD` partitions are pruned.
- The stability double-scan was removed. Each daily run scans once.
- Scan progress is logged every 20 account directories by default.
- Download progress is logged every 100 files by default.
- SFTP connection and operation timeouts are configurable.
- SFTP directory/stat/open operations retry and log the exact path and attempt.
- Files are inserted into `mail_transfer_manifest` as `pending` before download.
- A file deleted after discovery is retained as `missing` with the error message and timestamp.
- Transient download failures use the `retry` status before the final `failed` status.
- `last_seen_at` records the latest scan in which the exact remote file identity was observed.

Account synchronization remains available only to enrich employee/mailbox metadata. It is not used to decide which SFTP directories are collected.

## New `.env` settings

```env
SFTP_CONNECT_TIMEOUT=20
SFTP_OPERATION_TIMEOUT=60
SFTP_OPERATION_RETRY_COUNT=2
SFTP_OPERATION_RETRY_WAIT_SECONDS=3
SCAN_PROGRESS_EVERY_ACCOUNTS=20
DOWNLOAD_PROGRESS_EVERY_FILES=100
```

`STABILITY_WAIT_SECONDS` is retained for compatibility but is not used by the V6.3.3 downloader.

## Upgrade

1. Back up the current program and database.
2. Replace the program directory with V6.3.3.
3. Copy the new SFTP settings into `.env` or use their defaults.
4. Run `upgrade_v6_3_3.bat` once.
5. Run `run_download.bat` and inspect `logs/download.log`.

Expected progress logs:

```text
SFTP scan started root=/mdata/10 date=20260720 account_dirs=592 mode=one_pass_walk
SFTP scan progress accounts=20/592 files=... failed_accounts=0 elapsed=... current=...
Download queue prepared remote_found=... pending=... skipped=... deferred=...
Download progress files=100/... downloaded=... missing=... failed=...
```
