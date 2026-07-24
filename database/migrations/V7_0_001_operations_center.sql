-- MailTube V7 Operations Center
CREATE TABLE IF NOT EXISTS mail_system_setting (
 setting_key VARCHAR(120) PRIMARY KEY, setting_value TEXT NOT NULL, value_type VARCHAR(24) NOT NULL DEFAULT 'text',
 description TEXT, updated_by TEXT, updated_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS ix_manifest_parse_failure ON mail_transfer_manifest(status,last_parse_attempt_at DESC) WHERE status='parse_failed';
CREATE INDEX IF NOT EXISTS ix_evidence_event_created ON mail_evidence_event(event_at DESC);
CREATE INDEX IF NOT EXISTS ix_inline_download_url_created ON mail_inline_download(source_url,created_at DESC);
INSERT INTO mail_system_setting(setting_key,setting_value,description) VALUES
 ('image.external_policy','preserve','외부 이미지 실패 시 원본 URL 보존'),
 ('image.tracker_policy','preserve','추적 이미지 처리 정책'),
 ('evidence.verify_before_parse','true','파싱 전 SHA-256 검증'),
 ('audit.retention_days','365','감사 로그 보존 일수'),
 ('parser.failure_retention_days','365','파싱 실패 이력 보존 일수')
ON CONFLICT(setting_key) DO NOTHING;
