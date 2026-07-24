BEGIN;
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS first_downloaded_at TIMESTAMPTZ;
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS last_verified_at TIMESTAMPTZ;
ALTER TABLE mail_transfer_manifest ADD COLUMN IF NOT EXISTS integrity_status VARCHAR(16) NOT NULL DEFAULT 'unverified';
UPDATE mail_transfer_manifest SET first_downloaded_at=downloaded_at WHERE first_downloaded_at IS NULL AND downloaded_at IS NOT NULL;
CREATE TABLE IF NOT EXISTS mail_evidence_event (
 id BIGSERIAL PRIMARY KEY, manifest_id BIGINT NOT NULL REFERENCES mail_transfer_manifest(id) ON DELETE CASCADE,
 event_type VARCHAR(32) NOT NULL, event_at TIMESTAMPTZ NOT NULL DEFAULT now(), actor TEXT NOT NULL DEFAULT 'mailpull',
 local_path TEXT, size_bytes BIGINT, sha256 CHAR(64), expected_sha256 CHAR(64), result VARCHAR(16) NOT NULL,
 details JSONB NOT NULL DEFAULT '{}'::jsonb);
CREATE INDEX IF NOT EXISTS ix_evidence_event_manifest ON mail_evidence_event(manifest_id,event_at);
COMMIT;
