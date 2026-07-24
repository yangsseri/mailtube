CREATE TABLE IF NOT EXISTS mail_transfer_manifest (
    id BIGSERIAL PRIMARY KEY,
    source_host TEXT NOT NULL,
    remote_path TEXT NOT NULL,
    remote_size BIGINT NOT NULL,
    remote_mtime BIGINT NOT NULL,
    backup_date DATE,
    local_path TEXT,
    local_size BIGINT,
    sha256 CHAR(64),
    current_sha256 CHAR(64),
    parsed_sha256 CHAR(64),
    integrity_mismatch_at TIMESTAMPTZ,
    status VARCHAR(24) NOT NULL DEFAULT 'pending',
    retry_count INTEGER NOT NULL DEFAULT 0,
    parse_retry_count INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    parse_error TEXT,
    discovered_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    downloaded_at TIMESTAMPTZ,
    first_downloaded_at TIMESTAMPTZ,
    last_verified_at TIMESTAMPTZ,
    integrity_status VARCHAR(16) NOT NULL DEFAULT 'unverified',
    parsed_at TIMESTAMPTZ,
    missing_at TIMESTAMPTZ,
    last_attempt_at TIMESTAMPTZ,
    last_parse_attempt_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source_host, remote_path, remote_size, remote_mtime)
);
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS backup_date DATE;
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS retry_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS parse_retry_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS parse_error TEXT;
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS parsed_at TIMESTAMPTZ;
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS missing_at TIMESTAMPTZ;
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS last_attempt_at TIMESTAMPTZ;
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS last_parse_attempt_at TIMESTAMPTZ;
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now();
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS first_downloaded_at TIMESTAMPTZ;
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS last_verified_at TIMESTAMPTZ;
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS integrity_status VARCHAR(16) NOT NULL DEFAULT 'unverified';
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS current_sha256 CHAR(64);
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS parsed_sha256 CHAR(64);
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS integrity_mismatch_at TIMESTAMPTZ;
UPDATE mail_transfer_manifest SET first_downloaded_at=downloaded_at WHERE first_downloaded_at IS NULL AND downloaded_at IS NOT NULL;
CREATE TABLE IF NOT EXISTS mail_evidence_event (id BIGSERIAL PRIMARY KEY, manifest_id BIGINT NOT NULL REFERENCES mail_transfer_manifest(id) ON DELETE CASCADE, event_type VARCHAR(32) NOT NULL, event_at TIMESTAMPTZ NOT NULL DEFAULT now(), actor TEXT NOT NULL DEFAULT 'mailpull', local_path TEXT, size_bytes BIGINT, sha256 CHAR(64), expected_sha256 CHAR(64), result VARCHAR(16) NOT NULL, details JSONB NOT NULL DEFAULT '{}'::jsonb);
CREATE INDEX IF NOT EXISTS ix_evidence_event_manifest ON mail_evidence_event(manifest_id,event_at);

UPDATE mail_transfer_manifest
   SET backup_date = to_date(substring(remote_path from '/([0-9]{8})/'), 'YYYYMMDD')
 WHERE backup_date IS NULL AND remote_path ~ '/[0-9]{8}/';

CREATE TABLE IF NOT EXISTS mail_account_master (
    id BIGSERIAL PRIMARY KEY,
    remote_user_id BIGINT NOT NULL UNIQUE,
    mail_user_seq BIGINT,
    message_store TEXT,
    mail_uid TEXT,
    email_address TEXT,
    employee_number TEXT,
    employee_name TEXT NOT NULL,
    account_status TEXT,
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS mail_message_metadata (
    id BIGSERIAL PRIMARY KEY,
    manifest_id BIGINT NOT NULL UNIQUE REFERENCES mail_transfer_manifest(id) ON DELETE CASCADE,
    account_master_id BIGINT REFERENCES mail_account_master(id),
    mailbox_account_id TEXT,
    mailbox_address TEXT,
    employee_number TEXT,
    employee_name TEXT,
    mail_direction VARCHAR(16) NOT NULL DEFAULT 'unknown',
    is_internal BOOLEAN NOT NULL DEFAULT FALSE,
    message_id TEXT,
    subject TEXT,
    sent_at TIMESTAMPTZ,
    received_at TIMESTAMPTZ,
    effective_mail_at TIMESTAMPTZ,
    mail_from TEXT[] NOT NULL DEFAULT '{}',
    mail_to TEXT[] NOT NULL DEFAULT '{}',
    mail_cc TEXT[] NOT NULL DEFAULT '{}',
    mail_bcc TEXT[] NOT NULL DEFAULT '{}',
    reply_to TEXT[] NOT NULL DEFAULT '{}',
    in_reply_to TEXT,
    reference_ids TEXT[] NOT NULL DEFAULT '{}',
    thread_key CHAR(64),
    body_text TEXT,
    body_html TEXT,
    attachment_count INTEGER NOT NULL DEFAULT 0,
    attachment_total_size BIGINT NOT NULL DEFAULT 0,
    parsed_headers JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE mail_message_metadata ADD COLUMN IF NOT EXISTS account_master_id BIGINT REFERENCES mail_account_master(id);
ALTER TABLE mail_message_metadata ADD COLUMN IF NOT EXISTS mailbox_account_id TEXT;
ALTER TABLE mail_message_metadata ADD COLUMN IF NOT EXISTS mailbox_address TEXT;
ALTER TABLE mail_message_metadata ADD COLUMN IF NOT EXISTS employee_number TEXT;
ALTER TABLE mail_message_metadata ADD COLUMN IF NOT EXISTS employee_name TEXT;
ALTER TABLE mail_message_metadata ADD COLUMN IF NOT EXISTS mail_direction VARCHAR(16) NOT NULL DEFAULT 'unknown';
ALTER TABLE mail_message_metadata ADD COLUMN IF NOT EXISTS is_internal BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE mail_message_metadata ADD COLUMN IF NOT EXISTS effective_mail_at TIMESTAMPTZ;
ALTER TABLE mail_message_metadata ADD COLUMN IF NOT EXISTS thread_key CHAR(64);

CREATE TABLE IF NOT EXISTS mail_attachment_blob (
    sha256 CHAR(64) PRIMARY KEY,
    size_bytes BIGINT NOT NULL,
    storage_path TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS mail_attachment_metadata (
    id BIGSERIAL PRIMARY KEY,
    message_metadata_id BIGINT NOT NULL REFERENCES mail_message_metadata(id) ON DELETE CASCADE,
    sequence_no INTEGER NOT NULL,
    filename TEXT,
    content_type TEXT NOT NULL,
    size_bytes BIGINT NOT NULL DEFAULT 0,
    content_id TEXT,
    content_disposition VARCHAR(16),
    is_inline BOOLEAN NOT NULL DEFAULT FALSE,
    referenced_by_html BOOLEAN NOT NULL DEFAULT FALSE,
    sha256 CHAR(64) REFERENCES mail_attachment_blob(sha256),
    UNIQUE(message_metadata_id, sequence_no)
);
ALTER TABLE mail_attachment_metadata ADD COLUMN IF NOT EXISTS sha256 CHAR(64) REFERENCES mail_attachment_blob(sha256);
ALTER TABLE mail_attachment_metadata ADD COLUMN IF NOT EXISTS content_disposition VARCHAR(16);
ALTER TABLE mail_attachment_metadata ADD COLUMN IF NOT EXISTS is_inline BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE mail_attachment_metadata ADD COLUMN IF NOT EXISTS referenced_by_html BOOLEAN NOT NULL DEFAULT FALSE;

CREATE TABLE IF NOT EXISTS mail_search_audit (
    id BIGSERIAL PRIMARY KEY,
    username TEXT NOT NULL,
    action VARCHAR(32) NOT NULL,
    message_metadata_id BIGINT REFERENCES mail_message_metadata(id),
    attachment_id BIGINT REFERENCES mail_attachment_metadata(id),
    query_params JSONB NOT NULL DEFAULT '{}'::jsonb,
    client_ip INET,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_manifest_status ON mail_transfer_manifest(status);
CREATE INDEX IF NOT EXISTS ix_manifest_backup_date ON mail_transfer_manifest(backup_date);
CREATE INDEX IF NOT EXISTS ix_account_seq ON mail_account_master(mail_user_seq);
CREATE INDEX IF NOT EXISTS ix_account_email ON mail_account_master(lower(email_address));
CREATE INDEX IF NOT EXISTS ix_account_employee ON mail_account_master(employee_number);
CREATE INDEX IF NOT EXISTS ix_message_sent ON mail_message_metadata(sent_at);
CREATE INDEX IF NOT EXISTS ix_message_received ON mail_message_metadata(received_at);
CREATE INDEX IF NOT EXISTS ix_message_effective ON mail_message_metadata(effective_mail_at);
CREATE INDEX IF NOT EXISTS ix_message_direction ON mail_message_metadata(mail_direction);
CREATE INDEX IF NOT EXISTS ix_message_thread ON mail_message_metadata(thread_key);
CREATE INDEX IF NOT EXISTS ix_message_subject_trgm_placeholder ON mail_message_metadata(subject);
CREATE INDEX IF NOT EXISTS ix_message_from ON mail_message_metadata USING GIN(mail_from);
CREATE INDEX IF NOT EXISTS ix_message_to ON mail_message_metadata USING GIN(mail_to);
CREATE INDEX IF NOT EXISTS ix_attachment_filename ON mail_attachment_metadata(filename);

-- V6.4 audit enhancements
ALTER TABLE mail_search_audit ADD COLUMN IF NOT EXISTS user_agent TEXT;
ALTER TABLE mail_search_audit ADD COLUMN IF NOT EXISTS http_method VARCHAR(10);
ALTER TABLE mail_search_audit ADD COLUMN IF NOT EXISTS request_path TEXT;
ALTER TABLE mail_search_audit ADD COLUMN IF NOT EXISTS result VARCHAR(16) NOT NULL DEFAULT 'SUCCESS';
ALTER TABLE mail_search_audit ADD COLUMN IF NOT EXISTS detail JSONB NOT NULL DEFAULT '{}'::jsonb;
CREATE INDEX IF NOT EXISTS ix_audit_created_at ON mail_search_audit(created_at DESC);
CREATE INDEX IF NOT EXISTS ix_audit_username_created ON mail_search_audit(username, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_audit_action_created ON mail_search_audit(action, created_at DESC);

-- V6.5A inline image collection status and diagnostics

ALTER TABLE mail_message_metadata ADD COLUMN IF NOT EXISTS image_status VARCHAR(24) NOT NULL DEFAULT 'not_required';

CREATE TABLE IF NOT EXISTS mail_inline_download (
    id BIGSERIAL PRIMARY KEY,
    manifest_id BIGINT NOT NULL REFERENCES mail_transfer_manifest(id) ON DELETE CASCADE,
    message_metadata_id BIGINT REFERENCES mail_message_metadata(id) ON DELETE CASCADE,
    source_url TEXT NOT NULL,
    status VARCHAR(16) NOT NULL,
    http_status INTEGER,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    content_type TEXT,
    size_bytes BIGINT,
    sha256 CHAR(64),
    content_id TEXT,
    filename TEXT,
    error_message TEXT,
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS mail_inline_image (
    id BIGSERIAL PRIMARY KEY,
    message_metadata_id BIGINT NOT NULL REFERENCES mail_message_metadata(id) ON DELETE CASCADE,
    attachment_metadata_id BIGINT REFERENCES mail_attachment_metadata(id) ON DELETE SET NULL,
    source_url TEXT NOT NULL,
    content_id TEXT NOT NULL,
    content_type TEXT NOT NULL,
    filename TEXT,
    sha256 CHAR(64) NOT NULL REFERENCES mail_attachment_blob(sha256),
    size_bytes BIGINT NOT NULL,
    storage_path TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(message_metadata_id, source_url)
);

CREATE INDEX IF NOT EXISTS ix_message_image_status ON mail_message_metadata(image_status);
CREATE INDEX IF NOT EXISTS ix_inline_download_manifest ON mail_inline_download(manifest_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_inline_download_status ON mail_inline_download(status, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_inline_image_message ON mail_inline_image(message_metadata_id);

