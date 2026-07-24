from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime

import psycopg
from psycopg.rows import dict_row

LOG = logging.getLogger("mailpull.account_sync")

ACTIVE_QUERY = """
SELECT a.message_store,
       a.mail_uid,
       b.id AS remote_user_id,
       b.name AS employee_name,
       b.login_id || '@ksnet.co.kr' AS email_address,
       b.employee_number,
       b.created_at,
       b.deleted_at,
       b.status,
       a.mail_user_seq
  FROM mail_user a
  JOIN go_users b ON a.mail_user_seq = b.mail_user_seq
"""

ALL_USERS_QUERY = """
SELECT a.id AS remote_user_id,
       a.name AS employee_name,
       a.login_id,
       a.login_id || '@ksnet.co.kr' AS current_email_address,
       a.employee_number,
       a.created_at,
       a.deleted_at,
       a.status,
       a.mail_user_seq
  FROM go_users a
"""


@dataclass(frozen=True)
class SyncResult:
    active_rows: int
    user_rows: int
    upserted: int
    closed: int


def sync_accounts(remote_dsn: str, local_dsn: str) -> SyncResult:
    """Synchronize account ownership history once per collector run.

    Active rows provide message_store/mail_uid/current email. All-user rows provide
    terminated users and validity timestamps. For deleted users whose login_id was
    anonymized, the previously synchronized local email is preserved.
    """
    with psycopg.connect(
        remote_dsn,
        row_factory=dict_row,
        options="-c datestyle=ISO,YMD -c intervalstyle=postgres",
    ) as remote:
        active = remote.execute(ACTIVE_QUERY).fetchall()
        users = remote.execute(ALL_USERS_QUERY).fetchall()

    active_by_user = {int(row["remote_user_id"]): row for row in active}
    upserted = closed = 0
    with psycopg.connect(local_dsn, row_factory=dict_row) as local:
        for user in users:
            remote_user_id = int(user["remote_user_id"])
            active_row = active_by_user.get(remote_user_id)
            existing = local.execute(
                "SELECT email_address, mail_user_seq, message_store, mail_uid FROM mail_account_master WHERE remote_user_id=%s",
                (remote_user_id,),
            ).fetchone()

            login_id = str(user.get("login_id") or "")
            deleted_alias = login_id.startswith("__(deleted)")
            email_address = None
            if active_row:
                email_address = active_row.get("email_address")
            elif existing and existing.get("email_address"):
                email_address = existing["email_address"]
            elif not deleted_alias:
                email_address = user.get("current_email_address")

            mail_user_seq = active_row.get("mail_user_seq") if active_row else (existing.get("mail_user_seq") if existing else user.get("mail_user_seq"))
            message_store = active_row.get("message_store") if active_row else (existing.get("message_store") if existing else None)
            mail_uid = active_row.get("mail_uid") if active_row else (existing.get("mail_uid") if existing else None)
            is_active = active_row is not None and user.get("deleted_at") is None and str(user.get("status") or "").upper() != "DELETE"

            local.execute(
                """
                INSERT INTO mail_account_master
                  (remote_user_id,mail_user_seq,message_store,mail_uid,email_address,employee_number,
                   employee_name,account_status,valid_from,valid_to,is_active,last_synced_at,updated_at)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now(),now())
                ON CONFLICT (remote_user_id) DO UPDATE SET
                  mail_user_seq=COALESCE(EXCLUDED.mail_user_seq,mail_account_master.mail_user_seq),
                  message_store=COALESCE(EXCLUDED.message_store,mail_account_master.message_store),
                  mail_uid=COALESCE(EXCLUDED.mail_uid,mail_account_master.mail_uid),
                  email_address=COALESCE(EXCLUDED.email_address,mail_account_master.email_address),
                  employee_number=EXCLUDED.employee_number,
                  employee_name=EXCLUDED.employee_name,
                  account_status=EXCLUDED.account_status,
                  valid_from=EXCLUDED.valid_from,
                  valid_to=EXCLUDED.valid_to,
                  is_active=EXCLUDED.is_active,
                  last_synced_at=now(),updated_at=now()
                """,
                (
                    remote_user_id, mail_user_seq, message_store, mail_uid, email_address,
                    user.get("employee_number"), user.get("employee_name"), user.get("status"),
                    user.get("created_at"), user.get("deleted_at"), is_active,
                ),
            )
            upserted += 1
            if not is_active:
                closed += 1

        # Active rows not returned by all-user query are still kept and refreshed.
        for remote_user_id, row in active_by_user.items():
            if any(int(u["remote_user_id"]) == remote_user_id for u in users):
                continue
            local.execute(
                """INSERT INTO mail_account_master
                   (remote_user_id,mail_user_seq,message_store,mail_uid,email_address,employee_name,
                    account_status,is_active,last_synced_at,updated_at)
                   VALUES (%s,%s,%s,%s,%s,%s,'ONLINE',TRUE,now(),now())
                   ON CONFLICT (remote_user_id) DO UPDATE SET
                    mail_user_seq=EXCLUDED.mail_user_seq,message_store=EXCLUDED.message_store,
                    mail_uid=EXCLUDED.mail_uid,email_address=EXCLUDED.email_address,
                    employee_name=EXCLUDED.employee_name,is_active=TRUE,last_synced_at=now(),updated_at=now()""",
                (remote_user_id, row.get("mail_user_seq"), row.get("message_store"), row.get("mail_uid"), row.get("email_address"), row.get("employee_name")),
            )
            upserted += 1

    result = SyncResult(len(active), len(users), upserted, closed)
    LOG.info("Account sync active=%d users=%d upserted=%d inactive=%d", result.active_rows, result.user_rows, result.upserted, result.closed)
    return result
