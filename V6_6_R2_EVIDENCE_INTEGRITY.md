# MailTube V6.6 R2 - Evidence integrity

## Added
- Original EML SHA-256 is fixed at first verified download. A later conflicting download is rejected.
- Every parse verifies the current file against the stored SHA-256 before reading it.
- Download and integrity-check events are appended to `mail_evidence_event`.
- `first_downloaded_at`, `last_verified_at`, and `integrity_status` are recorded.
- Downloaded EML files are marked read-only as an operational guard.
- `run_verify.bat YYYYMMDD` performs an independent integrity pass.

## Important
Read-only and SHA-256 improve integrity evidence but are not equivalent to statutory trusted storage or WORM. Keep backups, access controls, time synchronization, retention policy, and export/audit procedures. Never rewrite the original EML; HTML/image rewriting remains derived viewer data only.
