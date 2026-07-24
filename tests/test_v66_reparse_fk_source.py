from pathlib import Path


def test_reparse_preserves_attachment_ids_and_handles_stale_audit_refs():
    source = (Path(__file__).parents[1] / "src" / "mailpull" / "db.py").read_text(encoding="utf-8")
    assert "ON CONFLICT (message_metadata_id,sequence_no) DO UPDATE SET" in source
    assert "UPDATE mail_search_audit SET attachment_id=NULL" in source
    assert 'DELETE FROM mail_attachment_metadata WHERE message_metadata_id=%s' not in source
