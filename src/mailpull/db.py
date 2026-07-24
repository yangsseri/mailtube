from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Iterable, Iterator, Sequence

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .models import RemoteFile
from .parser import ParsedMail
from .moira_images import ImageDownloadEvent

SCHEMA_SQL = r"""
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

CREATE TABLE IF NOT EXISTS mail_evidence_event (
    id BIGSERIAL PRIMARY KEY,
    manifest_id BIGINT NOT NULL REFERENCES mail_transfer_manifest(id) ON DELETE CASCADE,
    event_type VARCHAR(32) NOT NULL,
    event_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor TEXT NOT NULL DEFAULT 'mailpull',
    local_path TEXT,
    size_bytes BIGINT,
    sha256 CHAR(64),
    expected_sha256 CHAR(64),
    result VARCHAR(16) NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb
);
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
"""

SourceIdentity = tuple[str, str, int, int]
SKIP_DOWNLOAD_STATUSES = ("downloaded", "parsed", "parse_failed", "uploaded", "completed")


def _account_id_from_path(remote_path: str) -> str | None:
    parts = PurePosixPath(remote_path).parts
    try:
        idx = parts.index("10")
    except ValueError:
        return None
    if len(parts) > idx + 2 and parts[idx + 1].isdigit():
        return parts[idx + 1]
    return None


def _domain(address: str) -> str:
    return address.rsplit("@", 1)[-1].strip().lower().rstrip(".") if "@" in address else ""


def _normalize_domains(domains: Iterable[str]) -> set[str]:
    return {str(item).strip().lower().lstrip("@").rstrip(".") for item in domains if str(item).strip()}


class ManifestRepository:
    def __init__(self, dsn: str, company_domains: tuple[str, ...] = ("ksnet.co.kr",), attachment_store_dir: Path | None = None, extract_attachments: bool = False):
        self.dsn = dsn
        self.company_domains = _normalize_domains(company_domains) or {"ksnet.co.kr"}
        self.attachment_store_dir = attachment_store_dir
        self.extract_attachments = extract_attachments

    @contextmanager
    def connect(self) -> Iterator[psycopg.Connection]:
        with psycopg.connect(self.dsn, row_factory=dict_row) as conn:
            yield conn

    @staticmethod
    def identity(source_host: str, item: RemoteFile) -> SourceIdentity:
        return source_host, item.remote_path, item.size, item.mtime

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.execute(SCHEMA_SQL)

    @contextmanager
    def job_lock(self, job_name: str) -> Iterator[bool]:
        """Acquire a PostgreSQL session advisory lock for the lifetime of the context.

        The lock is automatically released when the connection closes, including most
        abnormal process termination cases.  This prevents stale local lock folders
        and also protects against duplicate runs launched from different hosts.
        """
        with psycopg.connect(self.dsn, row_factory=dict_row) as conn:
            row = conn.execute(
                "SELECT pg_try_advisory_lock(hashtextextended(%s, 0)) AS acquired",
                (job_name,),
            ).fetchone()
            acquired = bool(row and row["acquired"])
            if not acquired:
                yield False
                return
            try:
                yield True
            finally:
                try:
                    conn.execute(
                        "SELECT pg_advisory_unlock(hashtextextended(%s, 0))",
                        (job_name,),
                    )
                except Exception:
                    # Closing the PostgreSQL session releases a session advisory lock.
                    pass

    def load_existing_downloads(self, source_host: str, items: Sequence[RemoteFile], chunk_size: int = 500) -> set[SourceIdentity]:
        if not items:
            return set()
        found: set[SourceIdentity] = set()
        with self.connect() as conn:
            for start in range(0, len(items), chunk_size):
                chunk = items[start:start + chunk_size]
                values_sql = ",".join(["(%s,%s,%s,%s)"] * len(chunk))
                params: list[object] = []
                for item in chunk:
                    params.extend((source_host, item.remote_path, item.size, item.mtime))
                sql = f"""SELECT m.source_host,m.remote_path,m.remote_size,m.remote_mtime
                          FROM mail_transfer_manifest m
                          JOIN (VALUES {values_sql}) v(source_host,remote_path,remote_size,remote_mtime)
                            ON (m.source_host,m.remote_path,m.remote_size,m.remote_mtime)
                             = (v.source_host,v.remote_path,v.remote_size,v.remote_mtime)
                         WHERE m.status=ANY(%s)"""
                params.append(list(SKIP_DOWNLOAD_STATUSES))
                rows = conn.execute(sql, params).fetchall()
                found.update((str(r["source_host"]), str(r["remote_path"]), int(r["remote_size"]), int(r["remote_mtime"])) for r in rows)
        return found

    def status_counts_for_date(self, target_date: str) -> dict[str, int]:
        with self.connect() as conn:
            rows = conn.execute("SELECT status,COUNT(*) AS count FROM mail_transfer_manifest WHERE backup_date=%s GROUP BY status", (target_date,)).fetchall()
        return {str(r["status"]): int(r["count"]) for r in rows}

    def mark_discovered_many(self, source_host: str, items: Iterable[RemoteFile]) -> None:
        rows = [
            (source_host, i.remote_path, i.size, i.mtime, i.date_key, list(SKIP_DOWNLOAD_STATUSES), list(SKIP_DOWNLOAD_STATUSES))
            for i in items
        ]
        if not rows:
            return
        sql = """INSERT INTO mail_transfer_manifest
                 (source_host,remote_path,remote_size,remote_mtime,backup_date,status,error_message,last_seen_at)
                 VALUES (%s,%s,%s,%s,to_date(%s,'YYYYMMDD'),'pending',NULL,now())
                 ON CONFLICT (source_host,remote_path,remote_size,remote_mtime)
                 DO UPDATE SET backup_date=EXCLUDED.backup_date,last_seen_at=now(),updated_at=now(),
                   status=CASE
                     WHEN mail_transfer_manifest.status = ANY(%s) THEN mail_transfer_manifest.status
                     ELSE 'pending'
                   END,
                   error_message=CASE
                     WHEN mail_transfer_manifest.status = ANY(%s) THEN mail_transfer_manifest.error_message
                     ELSE NULL
                   END"""
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.executemany(sql, rows)

    def mark_attempt(self, source_host: str, item: RemoteFile) -> None:
        with self.connect() as conn:
            conn.execute("""UPDATE mail_transfer_manifest SET status='downloading',retry_count=retry_count+1,
                         last_attempt_at=now(),updated_at=now(),error_message=NULL
                         WHERE source_host=%s AND remote_path=%s AND remote_size=%s AND remote_mtime=%s""", self.identity(source_host, item))

    def mark_downloaded(self, source_host: str, item: RemoteFile, local_path: Path, digest: str) -> None:
        with self.connect() as conn:
            row = conn.execute("""SELECT id,sha256 FROM mail_transfer_manifest
                                  WHERE source_host=%s AND remote_path=%s AND remote_size=%s AND remote_mtime=%s
                                  FOR UPDATE""", self.identity(source_host, item)).fetchone()
            if not row:
                raise RuntimeError("Manifest row not found while marking download")
            previous = str(row["sha256"] or "").strip()
            if previous and previous != digest:
                conn.execute("""INSERT INTO mail_evidence_event
                              (manifest_id,event_type,local_path,size_bytes,sha256,expected_sha256,result,details)
                              VALUES (%s,'DOWNLOAD_HASH_CONFLICT',%s,%s,%s,%s,'failed',%s)""",
                             (int(row["id"]), str(local_path), item.size, digest, previous, Jsonb({"remote_path": item.remote_path})))
                raise IOError(f"Original EML hash conflict: expected={previous} actual={digest}")
            conn.execute("""UPDATE mail_transfer_manifest SET status='downloaded',local_path=%s,local_size=%s,
                         sha256=COALESCE(sha256,%s),downloaded_at=now(),first_downloaded_at=COALESCE(first_downloaded_at,now()),
                         last_verified_at=now(),integrity_status='ok',current_sha256=%s,updated_at=now(),error_message=NULL
                         WHERE id=%s""", (str(local_path), item.size, digest, digest, int(row["id"])))
            conn.execute("""INSERT INTO mail_evidence_event
                          (manifest_id,event_type,local_path,size_bytes,sha256,expected_sha256,result,details)
                          VALUES (%s,'DOWNLOAD_VERIFIED',%s,%s,%s,%s,'ok',%s)""",
                         (int(row["id"]), str(local_path), item.size, digest, previous or digest, Jsonb({"remote_path": item.remote_path})))

    def verify_local_eml(self, manifest_id: int, local_path: Path) -> tuple[bool, str, str]:
        import hashlib
        hasher = hashlib.sha256()
        size = 0
        with local_path.open('rb') as fp:
            while True:
                chunk = fp.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                hasher.update(chunk)
        actual = hasher.hexdigest()
        with self.connect() as conn:
            row = conn.execute("SELECT sha256,local_size FROM mail_transfer_manifest WHERE id=%s FOR UPDATE", (manifest_id,)).fetchone()
            if not row:
                raise RuntimeError(f"Manifest not found: {manifest_id}")
            expected = str(row['sha256'] or '').strip()
            expected_size = int(row['local_size'] or 0)
            ok = bool(expected) and expected == actual and (expected_size == 0 or expected_size == size)
            status = 'ok' if ok else 'mismatch'
            conn.execute("""UPDATE mail_transfer_manifest
                             SET last_verified_at=now(),integrity_status=%s,current_sha256=%s,
                                 integrity_mismatch_at=CASE WHEN %s='mismatch' THEN COALESCE(integrity_mismatch_at,now()) ELSE integrity_mismatch_at END,
                                 updated_at=now()
                           WHERE id=%s""", (status, actual, status, manifest_id))
            conn.execute("""INSERT INTO mail_evidence_event
                          (manifest_id,event_type,local_path,size_bytes,sha256,expected_sha256,result,details)
                          VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                         (manifest_id, 'INTEGRITY_CHECK' if ok else 'HASH_MISMATCH', str(local_path), size, actual, expected or None,
                          'ok' if ok else 'warning', Jsonb({'expected_size': expected_size, 'parse_allowed': True})))
        return ok, expected, actual

    def verify_candidates(self, target_date: str, limit: int = 0) -> tuple[int, int]:
        candidates = self.load_parse_candidates(target_date, limit, include_parsed=True)
        ok_count = failed_count = 0
        for manifest_id, path in candidates:
            try:
                if not path.is_file():
                    raise FileNotFoundError(path)
                ok, expected, actual = self.verify_local_eml(manifest_id, path)
                if not ok:
                    raise IOError(f"EML integrity mismatch expected={expected} actual={actual}")
                ok_count += 1
            except Exception:
                failed_count += 1
        return ok_count, failed_count

    def mark_missing(self, source_host: str, item: RemoteFile, message: str) -> None:
        with self.connect() as conn:
            conn.execute("""UPDATE mail_transfer_manifest SET status='missing',error_message=%s,missing_at=now(),updated_at=now()
                         WHERE source_host=%s AND remote_path=%s AND remote_size=%s AND remote_mtime=%s""",
                         (message[:4000], *self.identity(source_host, item)))

    def mark_retry(self, source_host: str, item: RemoteFile, message: str) -> None:
        with self.connect() as conn:
            conn.execute("""UPDATE mail_transfer_manifest SET status='retry',error_message=%s,updated_at=now()
                         WHERE source_host=%s AND remote_path=%s AND remote_size=%s AND remote_mtime=%s""",
                         (message[:4000], *self.identity(source_host, item)))

    def mark_failed(self, source_host: str, item: RemoteFile, message: str) -> None:
        with self.connect() as conn:
            conn.execute("""UPDATE mail_transfer_manifest SET status='failed',error_message=%s,updated_at=now()
                         WHERE source_host=%s AND remote_path=%s AND remote_size=%s AND remote_mtime=%s""",
                         (message[:4000], *self.identity(source_host, item)))

    def load_parse_candidates(self, target_date: str, limit: int = 0, include_parsed: bool = False) -> list[tuple[int, Path]]:
        statuses = ["downloaded", "parse_failed"] + (["parsed"] if include_parsed else [])
        sql = """SELECT id,local_path FROM mail_transfer_manifest
                 WHERE backup_date=%s AND status=ANY(%s) AND local_path IS NOT NULL ORDER BY id"""
        params: list[object] = [target_date, statuses]
        if limit > 0:
            sql += " LIMIT %s"; params.append(limit)
        with self.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [(int(r["id"]), Path(str(r["local_path"]))) for r in rows]

    def _manifest_context(self, conn: psycopg.Connection, manifest_id: int) -> dict | None:
        return conn.execute(
            """SELECT remote_path,backup_date,remote_mtime,downloaded_at
                 FROM mail_transfer_manifest WHERE id=%s""",
            (manifest_id,),
        ).fetchone()

    def _resolve_account(self, conn: psycopg.Connection, manifest_id: int, effective_at: datetime | None, manifest: dict | None = None) -> dict | None:
        manifest = manifest or self._manifest_context(conn, manifest_id)
        account_id = _account_id_from_path(str(manifest["remote_path"])) if manifest else None
        if not account_id:
            return None

        # Prefer the account history valid at the mail date.  If old records were
        # parsed before account synchronization, fall back to the newest matching
        # mail_user_seq so reparsing can repair employee/direction metadata.
        account = conn.execute(
            """SELECT * FROM mail_account_master
                WHERE mail_user_seq=%s
                  AND (%s::timestamptz IS NULL OR valid_from IS NULL OR valid_from <= %s::timestamptz)
                  AND (%s::timestamptz IS NULL OR valid_to IS NULL OR %s::timestamptz < valid_to)
                ORDER BY is_active DESC,valid_from DESC NULLS LAST,id DESC LIMIT 1""",
            (int(account_id), effective_at, effective_at, effective_at, effective_at),
        ).fetchone()
        if account:
            return account
        return conn.execute(
            """SELECT * FROM mail_account_master
                 WHERE mail_user_seq=%s
                 ORDER BY is_active DESC,valid_to DESC NULLS FIRST,valid_from DESC NULLS LAST,id DESC
                 LIMIT 1""",
            (int(account_id),),
        ).fetchone()

    @staticmethod
    def _fallback_effective_at(parsed: ParsedMail, manifest: dict | None) -> datetime | None:
        if parsed.received_at or parsed.sent_at:
            return parsed.received_at or parsed.sent_at
        if manifest and manifest.get("remote_mtime"):
            try:
                return datetime.fromtimestamp(int(manifest["remote_mtime"]), tz=timezone.utc)
            except (TypeError, ValueError, OSError):
                pass
        if manifest and manifest.get("downloaded_at"):
            return manifest["downloaded_at"]
        if manifest and manifest.get("backup_date"):
            return datetime.combine(manifest["backup_date"], datetime.min.time(), tzinfo=timezone.utc)
        return None

    def save_parsed_mail(self, manifest_id: int, parsed: ParsedMail, image_events: Sequence[ImageDownloadEvent] = ()) -> None:
        visible_attachments = [a for a in parsed.attachments if not a.is_inline]
        attachment_total = sum(a.size_bytes for a in visible_attachments)
        headers = {"message_id": parsed.message_id, "in_reply_to": parsed.in_reply_to}
        with self.connect() as conn:
            manifest = self._manifest_context(conn, manifest_id)
            effective_at = self._fallback_effective_at(parsed, manifest)
            account = self._resolve_account(conn, manifest_id, effective_at, manifest)
            mailbox_address = str(account["email_address"]).lower() if account and account.get("email_address") else None
            mailbox_account_id = str(account["mail_user_seq"]) if account and account.get("mail_user_seq") is not None else None
            sender_set = {a.lower() for a in parsed.mail_from}
            recipient_set = {a.lower() for a in parsed.mail_to + parsed.mail_cc + parsed.mail_bcc}
            if mailbox_address and mailbox_address in sender_set:
                direction = "sent"
            elif mailbox_address and mailbox_address in recipient_set:
                direction = "received"
            else:
                direction = "unknown"
            all_parties = sender_set | recipient_set
            is_internal = bool(all_parties) and all(_domain(a) in self.company_domains for a in all_parties if "@" in a)

            row = conn.execute(
                """INSERT INTO mail_message_metadata
                  (manifest_id,account_master_id,mailbox_account_id,mailbox_address,employee_number,employee_name,
                   mail_direction,is_internal,message_id,subject,sent_at,received_at,effective_mail_at,
                   mail_from,mail_to,mail_cc,mail_bcc,reply_to,in_reply_to,reference_ids,thread_key,
                   body_text,body_html,attachment_count,attachment_total_size,parsed_headers,image_status,updated_at)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now())
                ON CONFLICT (manifest_id) DO UPDATE SET
                  account_master_id=EXCLUDED.account_master_id,mailbox_account_id=EXCLUDED.mailbox_account_id,
                  mailbox_address=EXCLUDED.mailbox_address,employee_number=EXCLUDED.employee_number,
                  employee_name=EXCLUDED.employee_name,mail_direction=EXCLUDED.mail_direction,
                  is_internal=EXCLUDED.is_internal,message_id=EXCLUDED.message_id,subject=EXCLUDED.subject,
                  sent_at=EXCLUDED.sent_at,received_at=EXCLUDED.received_at,effective_mail_at=EXCLUDED.effective_mail_at,
                  mail_from=EXCLUDED.mail_from,mail_to=EXCLUDED.mail_to,mail_cc=EXCLUDED.mail_cc,
                  mail_bcc=EXCLUDED.mail_bcc,reply_to=EXCLUDED.reply_to,in_reply_to=EXCLUDED.in_reply_to,
                  reference_ids=EXCLUDED.reference_ids,thread_key=EXCLUDED.thread_key,
                  body_text=EXCLUDED.body_text,body_html=EXCLUDED.body_html,
                  attachment_count=EXCLUDED.attachment_count,attachment_total_size=EXCLUDED.attachment_total_size,
                  parsed_headers=EXCLUDED.parsed_headers,image_status=EXCLUDED.image_status,updated_at=now()
                RETURNING id""",
                (
                    manifest_id, account["id"] if account else None, mailbox_account_id, mailbox_address,
                    account["employee_number"] if account else None, account["employee_name"] if account else None,
                    direction, is_internal, parsed.message_id, parsed.subject, parsed.sent_at, parsed.received_at,
                    effective_at, parsed.mail_from, parsed.mail_to, parsed.mail_cc, parsed.mail_bcc, parsed.reply_to,
                    parsed.in_reply_to, parsed.references, parsed.thread_key, parsed.body_text, parsed.body_html,
                    len(visible_attachments), attachment_total, Jsonb(headers),
                    ("ok" if image_events else "not_required"),
                ),
            ).fetchone()
            metadata_id = int(row["id"])
            # Inline-image rows are derived data and can be rebuilt safely.
            conn.execute("DELETE FROM mail_inline_image WHERE message_metadata_id=%s", (metadata_id,))

            # Do not delete every attachment row during reparse. Search/download audit rows
            # can reference mail_attachment_metadata.id, so wholesale deletion violates the
            # foreign-key constraint and also destroys stable attachment IDs. Instead, update
            # attachments in place by (message_metadata_id, sequence_no), then remove only
            # genuinely stale rows after detaching their audit references.
            for seq, attachment in enumerate(parsed.attachments, 1):
                storage_path = None
                if (self.extract_attachments or attachment.force_store) and self.attachment_store_dir:
                    storage_path_obj = self.attachment_store_dir / attachment.sha256[:2] / attachment.sha256[2:4] / attachment.sha256
                    storage_path_obj.parent.mkdir(parents=True, exist_ok=True)
                    if not storage_path_obj.exists():
                        temp = storage_path_obj.with_suffix(".part")
                        temp.write_bytes(attachment.payload)
                        temp.replace(storage_path_obj)
                    storage_path = str(storage_path_obj)
                conn.execute("""INSERT INTO mail_attachment_blob(sha256,size_bytes,storage_path)
                              VALUES (%s,%s,%s) ON CONFLICT (sha256) DO UPDATE SET
                              storage_path=COALESCE(mail_attachment_blob.storage_path,EXCLUDED.storage_path)""",
                             (attachment.sha256, attachment.size_bytes, storage_path))
                attachment_row = conn.execute("""INSERT INTO mail_attachment_metadata
                              (message_metadata_id,sequence_no,filename,content_type,size_bytes,content_id,content_disposition,is_inline,referenced_by_html,sha256)
                              VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                              ON CONFLICT (message_metadata_id,sequence_no) DO UPDATE SET
                              filename=EXCLUDED.filename,content_type=EXCLUDED.content_type,
                              size_bytes=EXCLUDED.size_bytes,content_id=EXCLUDED.content_id,
                              content_disposition=EXCLUDED.content_disposition,is_inline=EXCLUDED.is_inline,
                              referenced_by_html=EXCLUDED.referenced_by_html,sha256=EXCLUDED.sha256
                              RETURNING id""",
                             (metadata_id, seq, attachment.filename, attachment.content_type, attachment.size_bytes, attachment.content_id,
                              attachment.content_disposition, attachment.is_inline, attachment.referenced_by_html, attachment.sha256)).fetchone()
                if attachment.source_url:
                    conn.execute("""INSERT INTO mail_inline_image
                                  (message_metadata_id,attachment_metadata_id,source_url,content_id,content_type,filename,sha256,size_bytes,storage_path)
                                  VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                                  ON CONFLICT (message_metadata_id,source_url) DO UPDATE SET
                                  attachment_metadata_id=EXCLUDED.attachment_metadata_id,content_id=EXCLUDED.content_id,
                                  content_type=EXCLUDED.content_type,filename=EXCLUDED.filename,sha256=EXCLUDED.sha256,
                                  size_bytes=EXCLUDED.size_bytes,storage_path=EXCLUDED.storage_path""",
                                 (metadata_id, int(attachment_row["id"]), attachment.source_url, attachment.content_id,
                                  attachment.content_type, attachment.filename, attachment.sha256, attachment.size_bytes, storage_path))

            attachment_count = len(parsed.attachments)
            stale_rows = conn.execute(
                """SELECT id FROM mail_attachment_metadata
                   WHERE message_metadata_id=%s AND sequence_no > %s""",
                (metadata_id, attachment_count),
            ).fetchall()
            if stale_rows:
                stale_ids = [int(stale["id"]) for stale in stale_rows]
                conn.execute(
                    "UPDATE mail_search_audit SET attachment_id=NULL WHERE attachment_id = ANY(%s)",
                    (stale_ids,),
                )
                conn.execute(
                    "DELETE FROM mail_attachment_metadata WHERE id = ANY(%s)",
                    (stale_ids,),
                )

            self._insert_inline_download_events(conn, manifest_id, metadata_id, image_events)
            conn.execute("""UPDATE mail_transfer_manifest SET status='parsed',parsed_at=now(),last_parse_attempt_at=now(),
                         parsed_sha256=current_sha256,parse_error=NULL,updated_at=now() WHERE id=%s""", (manifest_id,))

    @staticmethod
    def _insert_inline_download_events(conn: psycopg.Connection, manifest_id: int, metadata_id: int | None, events: Sequence[ImageDownloadEvent]) -> None:
        for event in events:
            conn.execute("""INSERT INTO mail_inline_download
                          (manifest_id,message_metadata_id,source_url,status,http_status,attempt_count,content_type,
                           size_bytes,sha256,content_id,filename,error_message,started_at,finished_at)
                          VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                         (manifest_id, metadata_id, event.source_url, event.status, event.http_status,
                          event.attempt_count, event.content_type, event.size_bytes, event.sha256,
                          event.content_id, event.filename, (event.error_message or "")[:4000] or None,
                          event.started_at, event.finished_at))

    def record_inline_download_events(self, manifest_id: int, events: Sequence[ImageDownloadEvent]) -> None:
        if not events:
            return
        with self.connect() as conn:
            row = conn.execute("SELECT id FROM mail_message_metadata WHERE manifest_id=%s", (manifest_id,)).fetchone()
            metadata_id = int(row["id"]) if row else None
            self._insert_inline_download_events(conn, manifest_id, metadata_id, events)
            if metadata_id:
                failed = any(event.status == "failed" for event in events)
                conn.execute("UPDATE mail_message_metadata SET image_status=%s,updated_at=now() WHERE id=%s",
                             ("failed" if failed else "ok", metadata_id))

    def mark_parse_failed(self, manifest_id: int, message: str) -> None:
        with self.connect() as conn:
            conn.execute("""UPDATE mail_transfer_manifest SET status='parse_failed',parse_retry_count=parse_retry_count+1,
                         last_parse_attempt_at=now(),parse_error=%s,updated_at=now() WHERE id=%s""", (message[:4000], manifest_id))
