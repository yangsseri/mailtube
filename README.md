# Mail Archive Collector V5

V5 combines the verified V4 SFTP pull/manifest/parser flow with account ownership history, sent/received classification, mail-thread grouping, attachment SHA-256 deduplication, and an administrator-only Django web app source.

## Collector flow

1. Synchronize Moira account data once from the remote PostgreSQL database.
2. List the target date directory on the mail server.
3. Load existing manifest keys in batches and skip completed downloads before opening remote files.
4. Download new files to `.part`, verify size/mtime/SHA-256, then rename atomically.
5. Parse EML metadata and body.
6. Resolve mailbox owner by path account ID and message date validity (`valid_from <= mail date < valid_to`).
7. Classify `sent`, `received`, or `unknown`; separately mark internal/external mail.
8. Build a thread key from References/In-Reply-To/Message-ID.
9. Hash attachments and optionally write one deduplicated copy per SHA-256.

## Important account-history behavior

When the remote system clears `mail_user_seq` and anonymizes `login_id` after termination, V5 preserves the previously synchronized email and mail-user sequence in the local account master. This enables old mail to remain associated with the former employee. If a deleted user was never synchronized before anonymization, the original email cannot be reconstructed from the provided remote tables alone and must be supplied from another historical source.

## Run

```bat
.venv\Scripts\python.exe -m mailpull.puller --env-file .env --date 20260715
```

Parse only, while still syncing accounts once:

```bat
.venv\Scripts\python.exe -m mailpull.puller --env-file .env --date 20260715 --parse-only
```

Skip account sync for an isolated test:

```bat
.venv\Scripts\python.exe -m mailpull.puller --env-file .env --date 20260715 --parse-only --skip-account-sync
```

## Administrator-only Django source

See `web/README_DJANGO.md`. V5 intentionally uses PostgreSQL search only. OpenSearch is deferred to the next version.

## One-time V4 to V5 metadata rebuild

Existing rows with `status=parsed` must be reparsed once to populate account owner, direction, internal/external, thread, and attachment hash fields:

```bat
.venv\Scripts\python.exe -m mailpull.puller --env-file .env --date 20260715 --parse-only --reparse
```

Use `MAX_PARSE_FILES_PER_RUN` to split the rebuild into smaller runs.


## V6.3.1 보완

계정 매핑과 날짜 표시 복구는 `V6_3_1_README.md`를 참고하십시오.
