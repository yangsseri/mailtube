from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    sftp_host: str
    sftp_port: int
    sftp_user: str
    sftp_password: str
    sftp_host_key_policy: str
    sftp_connect_timeout: int
    sftp_operation_timeout: int
    sftp_operation_retry_count: int
    sftp_operation_retry_wait_seconds: float
    scan_progress_every_accounts: int
    download_progress_every_files: int
    remote_base_dir: str
    target_dir: Path
    transfer_date_offset_days: int
    stability_wait_seconds: int
    max_files_per_run: int
    sleep_between_files: float
    transfer_retry_count: int
    transfer_retry_wait_seconds: float
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    db_connect_timeout: int
    max_parse_files_per_run: int
    account_sync_enabled: bool
    account_db_host: str
    account_db_port: int
    account_db_name: str
    account_db_user: str
    account_db_password: str
    account_db_connect_timeout: int
    company_domains: tuple[str, ...]
    attachment_store_dir: Path | None
    extract_attachments: bool
    moira_image_enabled: bool
    moira_base_url: str
    moira_username: str
    moira_password: str
    moira_auth_type: str
    moira_login_path: str
    moira_username_field: str
    moira_password_field: str
    moira_login_extra_form: str
    moira_verify_ssl: bool
    moira_image_timeout: int
    moira_image_max_bytes: int
    moira_image_retry_count: int
    moira_image_retry_wait_seconds: float
    moira_image_store_dir: Path | None
    notify_email_enabled: bool
    smtp_host: str
    smtp_port: int
    smtp_starttls: bool
    smtp_user: str
    smtp_password: str
    smtp_timeout: int
    notify_email_from: str
    notify_email_to: tuple[str, ...]
    opensearch_enabled: bool

    @property
    def db_dsn(self) -> str:
        return (
            f"host={self.db_host} port={self.db_port} dbname={self.db_name} "
            f"user={self.db_user} password={self.db_password} "
            f"connect_timeout={self.db_connect_timeout}"
        )

    @property
    def account_db_dsn(self) -> str:
        return (
            f"host={self.account_db_host} port={self.account_db_port} dbname={self.account_db_name} "
            f"user={self.account_db_user} password={self.account_db_password} "
            f"connect_timeout={self.account_db_connect_timeout}"
        )


def load_settings(env_file: str | None = None) -> Settings:
    load_dotenv(env_file)
    required = ["SFTP_HOST", "SFTP_USER", "SFTP_PASSWORD", "FTP_TARGET_DIR", "DB_NAME", "DB_USER", "DB_PASSWORD"]
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise RuntimeError("Missing environment variables: " + ", ".join(missing))

    host_key_policy = os.getenv("SFTP_HOST_KEY_POLICY", "auto_add").strip().lower()
    if host_key_policy not in {"auto_add", "reject"}:
        raise RuntimeError("SFTP_HOST_KEY_POLICY must be auto_add or reject")

    domains = tuple(
        item.strip().lower()
        for item in os.getenv("COMPANY_DOMAINS", "ksnet.co.kr").split(",")
        if item.strip()
    )
    attachment_dir = os.getenv("ATTACHMENT_STORE_DIR", "").strip()
    account_sync_enabled = _bool("ACCOUNT_SYNC_ENABLED", False)
    moira_image_enabled = _bool("MOIRA_IMAGE_ENABLED", False)
    if moira_image_enabled:
        moira_missing = [name for name in ("MOIRA_BASE_URL", "MOIRA_USERNAME", "MOIRA_PASSWORD") if not os.getenv(name)]
        if moira_missing:
            raise RuntimeError("Missing Moira image variables: " + ", ".join(moira_missing))
    moira_store = os.getenv("MOIRA_IMAGE_STORE_DIR", "").strip()
    account_required = ["ACCOUNT_DB_HOST", "ACCOUNT_DB_NAME", "ACCOUNT_DB_USER", "ACCOUNT_DB_PASSWORD"]
    if account_sync_enabled:
        account_missing = [name for name in account_required if not os.getenv(name)]
        if account_missing:
            raise RuntimeError("Missing account sync variables: " + ", ".join(account_missing))

    return Settings(
        sftp_host=os.environ["SFTP_HOST"],
        sftp_port=int(os.getenv("SFTP_PORT", "22")),
        sftp_user=os.environ["SFTP_USER"],
        sftp_password=os.environ["SFTP_PASSWORD"],
        sftp_host_key_policy=host_key_policy,
        sftp_connect_timeout=max(1, int(os.getenv("SFTP_CONNECT_TIMEOUT", "20"))),
        sftp_operation_timeout=max(1, int(os.getenv("SFTP_OPERATION_TIMEOUT", "60"))),
        sftp_operation_retry_count=max(1, int(os.getenv("SFTP_OPERATION_RETRY_COUNT", "2"))),
        sftp_operation_retry_wait_seconds=max(0.0, float(os.getenv("SFTP_OPERATION_RETRY_WAIT_SECONDS", "3"))),
        scan_progress_every_accounts=max(1, int(os.getenv("SCAN_PROGRESS_EVERY_ACCOUNTS", "20"))),
        download_progress_every_files=max(1, int(os.getenv("DOWNLOAD_PROGRESS_EVERY_FILES", "100"))),
        remote_base_dir=os.getenv("REMOTE_BASE_DIR", "/mdata/10").rstrip("/"),
        target_dir=Path(os.environ["FTP_TARGET_DIR"]),
        transfer_date_offset_days=int(os.getenv("TRANSFER_DATE_OFFSET_DAYS", "1")),
        stability_wait_seconds=int(os.getenv("STABILITY_WAIT_SECONDS", "5")),
        max_files_per_run=int(os.getenv("MAX_FILES_PER_RUN", "0")),
        sleep_between_files=float(os.getenv("SLEEP_BETWEEN_FILES", "0.2")),
        transfer_retry_count=max(1, int(os.getenv("TRANSFER_RETRY_COUNT", "3"))),
        transfer_retry_wait_seconds=float(os.getenv("TRANSFER_RETRY_WAIT_SECONDS", "3")),
        db_host=os.getenv("DB_HOST", "127.0.0.1"),
        db_port=int(os.getenv("DB_PORT", "5432")),
        db_name=os.environ["DB_NAME"],
        db_user=os.environ["DB_USER"],
        db_password=os.environ["DB_PASSWORD"],
        db_connect_timeout=int(os.getenv("DB_CONNECT_TIMEOUT", "10")),
        max_parse_files_per_run=int(os.getenv("MAX_PARSE_FILES_PER_RUN", "0")),
        account_sync_enabled=account_sync_enabled,
        account_db_host=os.getenv("ACCOUNT_DB_HOST", ""),
        account_db_port=int(os.getenv("ACCOUNT_DB_PORT", "5432")),
        account_db_name=os.getenv("ACCOUNT_DB_NAME", ""),
        account_db_user=os.getenv("ACCOUNT_DB_USER", ""),
        account_db_password=os.getenv("ACCOUNT_DB_PASSWORD", ""),
        account_db_connect_timeout=int(os.getenv("ACCOUNT_DB_CONNECT_TIMEOUT", "10")),
        company_domains=domains,
        attachment_store_dir=Path(attachment_dir) if attachment_dir else None,
        extract_attachments=_bool("EXTRACT_ATTACHMENTS", False),
        moira_image_enabled=moira_image_enabled,
        moira_base_url=os.getenv("MOIRA_BASE_URL", "https://moira.ksnet.co.kr"),
        moira_username=os.getenv("MOIRA_USERNAME", ""),
        moira_password=os.getenv("MOIRA_PASSWORD", ""),
        moira_auth_type=os.getenv("MOIRA_AUTH_TYPE", "json").strip().lower(),
        moira_login_path=os.getenv("MOIRA_LOGIN_PATH", "/api/login"),
        moira_username_field=os.getenv("MOIRA_USERNAME_FIELD", "username"),
        moira_password_field=os.getenv("MOIRA_PASSWORD_FIELD", "password"),
        moira_login_extra_form=os.getenv("MOIRA_LOGIN_EXTRA_FORM", ""),
        moira_verify_ssl=_bool("MOIRA_VERIFY_SSL", True),
        moira_image_timeout=max(1, int(os.getenv("MOIRA_IMAGE_TIMEOUT", "30"))),
        moira_image_max_bytes=max(1, int(os.getenv("MOIRA_IMAGE_MAX_BYTES", "20971520"))),
        moira_image_retry_count=max(1, int(os.getenv("MOIRA_IMAGE_RETRY_COUNT", "3"))),
        moira_image_retry_wait_seconds=max(0.0, float(os.getenv("MOIRA_IMAGE_RETRY_WAIT_SECONDS", "2"))),
        moira_image_store_dir=Path(moira_store) if moira_store else Path(os.environ["FTP_TARGET_DIR"]) / "_mailtube_inline",
        notify_email_enabled=_bool("NOTIFY_EMAIL_ENABLED", True),
        smtp_host=os.getenv("SMTP_HOST", ""),
        smtp_port=int(os.getenv("SMTP_PORT", "25")),
        smtp_starttls=_bool("SMTP_STARTTLS", False),
        smtp_user=os.getenv("SMTP_USER", ""),
        smtp_password=os.getenv("SMTP_PASSWORD", ""),
        smtp_timeout=int(os.getenv("SMTP_TIMEOUT", "30")),
        notify_email_from=os.getenv("NOTIFY_EMAIL_FROM", "mail-archive@ksnet.co.kr"),
        notify_email_to=tuple(x.strip() for x in os.getenv("NOTIFY_EMAIL_TO", "").split(",") if x.strip()),
        opensearch_enabled=_bool("OPENSEARCH_ENABLED", False),
    )
