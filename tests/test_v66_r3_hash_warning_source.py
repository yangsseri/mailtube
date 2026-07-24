from pathlib import Path

def test_hash_mismatch_does_not_abort_parse():
    source = Path("src/mailpull/puller.py").read_text(encoding="utf-8")
    assert "HASH MISMATCH - parsing continues" in source
    assert "raise IOError(f'Original EML integrity mismatch" not in source

def test_evidence_hash_columns_present():
    source = Path("src/mailpull/db.py").read_text(encoding="utf-8")
    for token in ("current_sha256", "parsed_sha256", "integrity_mismatch_at", "HASH_MISMATCH"):
        assert token in source
