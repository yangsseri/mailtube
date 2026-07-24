from django.apps import AppConfig


class MailArchiveConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "mailarchive"

    def ready(self):
        from . import signals  # noqa: F401
