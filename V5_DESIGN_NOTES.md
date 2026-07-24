# V5 scope and decisions

- Search/view/download is limited to Django staff users only.
- OpenSearch and attachment full-text extraction are deferred to the next version.
- PostgreSQL supports date, employee, account, direction, sender, recipient, subject, plain-text body, and attachment filename searches.
- HTML body is stored but V5 web UI displays plain text only for safety.
- Mail threads use a deterministic hash of the root References entry, otherwise In-Reply-To, otherwise Message-ID.
- Attachments are always hashed. When `EXTRACT_ATTACHMENTS=true`, payloads are stored once by SHA-256 and reused by all messages.
- Every search, view, original download, and attachment download is written to `mail_search_audit`.
- Same email reuse is resolved with account validity dates. The mailbox path account ID is the primary identity, not the email address.
