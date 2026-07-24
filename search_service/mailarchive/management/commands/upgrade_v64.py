from django.core.management.base import BaseCommand
from django.db import connection, transaction

SQL = [
    """CREATE TABLE IF NOT EXISTS mail_search_audit (
        id BIGSERIAL PRIMARY KEY,
        username TEXT NOT NULL,
        action VARCHAR(32) NOT NULL,
        message_metadata_id BIGINT REFERENCES mail_message_metadata(id),
        attachment_id BIGINT REFERENCES mail_attachment_metadata(id),
        query_params JSONB NOT NULL DEFAULT '{}'::jsonb,
        client_ip INET,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )""",
    "ALTER TABLE mail_search_audit ADD COLUMN IF NOT EXISTS user_agent TEXT",
    "ALTER TABLE mail_search_audit ADD COLUMN IF NOT EXISTS http_method VARCHAR(10)",
    "ALTER TABLE mail_search_audit ADD COLUMN IF NOT EXISTS request_path TEXT",
    "ALTER TABLE mail_search_audit ADD COLUMN IF NOT EXISTS result VARCHAR(16) NOT NULL DEFAULT 'SUCCESS'",
    "ALTER TABLE mail_search_audit ADD COLUMN IF NOT EXISTS detail JSONB NOT NULL DEFAULT '{}'::jsonb",
    "CREATE INDEX IF NOT EXISTS ix_audit_created_at ON mail_search_audit(created_at DESC)",
    "CREATE INDEX IF NOT EXISTS ix_audit_username_created ON mail_search_audit(username, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS ix_audit_action_created ON mail_search_audit(action, created_at DESC)",
]


class Command(BaseCommand):
    help = "Apply MailVault V6.4 audit schema changes"

    def handle(self, *args, **options):
        with transaction.atomic(), connection.cursor() as cursor:
            for statement in SQL:
                cursor.execute(statement)
        self.stdout.write(self.style.SUCCESS("V6.4 audit schema upgrade completed."))
