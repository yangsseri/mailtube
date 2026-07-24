from __future__ import annotations

import argparse
from datetime import datetime

from .config import load_settings
from .db import ManifestRepository


def main() -> None:
    p = argparse.ArgumentParser(description="Search parsed EML metadata")
    p.add_argument("--env-file")
    p.add_argument("--date-type", choices=["sent", "received", "backup"], default="sent")
    p.add_argument("--from-date", required=True, help="YYYY-MM-DD")
    p.add_argument("--to-date", required=True, help="YYYY-MM-DD")
    p.add_argument("--from-address")
    p.add_argument("--to-address")
    p.add_argument("--subject")
    p.add_argument("--attachment")
    p.add_argument("--limit", type=int, default=100)
    args = p.parse_args()
    datetime.strptime(args.from_date, "%Y-%m-%d")
    datetime.strptime(args.to_date, "%Y-%m-%d")

    repo = ManifestRepository(load_settings(args.env_file).db_dsn)
    date_column = {"sent": "m.sent_at", "received": "m.received_at", "backup": "t.backup_date"}[args.date_type]
    clauses = [f"{date_column} >= %s::date", f"{date_column} < (%s::date + interval '1 day')"]
    params: list[object] = [args.from_date, args.to_date]
    if args.from_address:
        clauses.append("%s = ANY(m.mail_from)"); params.append(args.from_address.lower())
    if args.to_address:
        clauses.append("%s = ANY(m.mail_to)"); params.append(args.to_address.lower())
    if args.subject:
        clauses.append("m.subject ILIKE %s"); params.append(f"%{args.subject}%")
    if args.attachment:
        clauses.append("EXISTS (SELECT 1 FROM mail_attachment_metadata a WHERE a.message_metadata_id=m.id AND a.filename ILIKE %s)")
        params.append(f"%{args.attachment}%")
    params.append(args.limit)
    sql = f"""
      SELECT COALESCE(m.sent_at,m.received_at), m.received_at, m.mail_from, m.mail_to,
             m.subject, m.attachment_count, t.local_path
        FROM mail_message_metadata m
        JOIN mail_transfer_manifest t ON t.id=m.manifest_id
       WHERE {' AND '.join(clauses)}
       ORDER BY COALESCE(m.sent_at,m.received_at) DESC NULLS LAST
       LIMIT %s
    """
    with repo.connect() as conn:
        for row in conn.execute(sql, params):
            print(" | ".join("" if v is None else str(v) for v in row))

if __name__ == "__main__":
    main()
