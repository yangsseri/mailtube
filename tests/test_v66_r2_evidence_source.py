from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_evidence_integrity_hooks_present():
    db = (ROOT / 'src/mailpull/db.py').read_text(encoding='utf-8')
    puller = (ROOT / 'src/mailpull/puller.py').read_text(encoding='utf-8')
    assert 'mail_evidence_event' in db
    assert 'DOWNLOAD_HASH_CONFLICT' in db
    assert 'def verify_local_eml' in db
    assert 'Original EML integrity mismatch' in puller
    assert '--verify-only' in puller
