from django.core.management.base import BaseCommand
from django.db import connection, transaction

SQL = [
    "ALTER TABLE mail_message_metadata ADD COLUMN IF NOT EXISTS image_status VARCHAR(24) NOT NULL DEFAULT 'not_required'",
    """CREATE TABLE IF NOT EXISTS mail_inline_download (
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
    )""",
    """CREATE TABLE IF NOT EXISTS mail_inline_image (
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
    )""",
    "CREATE INDEX IF NOT EXISTS ix_message_image_status ON mail_message_metadata(image_status)",
    "CREATE INDEX IF NOT EXISTS ix_inline_download_manifest ON mail_inline_download(manifest_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS ix_inline_download_status ON mail_inline_download(status, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS ix_inline_image_message ON mail_inline_image(message_metadata_id)",
]


class Command(BaseCommand):
    help = "Apply MailTube V6.5A inline-image schema changes"

    def handle(self, *args, **options):
        with transaction.atomic(), connection.cursor() as cursor:
            for statement in SQL:
                cursor.execute(statement)
        self.stdout.write(self.style.SUCCESS("V6.5A inline-image schema upgrade completed."))
