# Changed Files V6.6

- `search_service/mailarchive/views.py`
  - SAMEORIGIN iframe response
  - `_safe_url()` implementation
  - CID/local/data image URL validation
- `search_service/mailarchive/templates/mailarchive/detail.html`
  - main tab renamed to `내용`
  - iframe sandbox allows same-origin for authenticated local inline images
- `src/mailpull/moira_images.py`
  - User-Agent updated to 6.6
- `pyproject.toml`
  - package version 0.6.6
- `tests/test_v66_viewer.py`
  - viewer regression tests

## V6.6 R1 - Reparse foreign-key fix

- `src/mailpull/db.py`
  - attachment metadata is now UPSERTed by `(message_metadata_id, sequence_no)`
  - existing attachment IDs are preserved during reparse
  - only stale attachment rows are removed
  - audit references for genuinely removed attachments are set to `NULL` before deletion
  - fixes `mail_search_audit_attachment_id_fkey` failures during reparse
- `apply_v6_6_update.bat`
  - reinstalls the local package into the existing virtual environment
