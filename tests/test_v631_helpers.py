from datetime import datetime, timezone

from mailpull.db import ManifestRepository, _account_id_from_path, _normalize_domains
from mailpull.parser import ParsedMail


def _parsed(sent_at=None, received_at=None):
    return ParsedMail(None, None, sent_at, received_at, [], [], [], [], [], None, [], None, None, None, [])


def test_account_id_from_real_path():
    assert _account_id_from_path('/mdata/10/701/701/20260719/a.eml') == '701'


def test_company_domain_normalization():
    assert _normalize_domains((' @KSNET.CO.KR. ', '')) == {'ksnet.co.kr'}


def test_effective_date_prefers_received():
    sent = datetime(2026, 7, 19, 8, tzinfo=timezone.utc)
    received = datetime(2026, 7, 19, 9, tzinfo=timezone.utc)
    assert ManifestRepository._fallback_effective_at(_parsed(sent, received), None) == received


def test_effective_date_uses_remote_mtime():
    expected = datetime(2026, 7, 19, 8, tzinfo=timezone.utc)
    parsed = _parsed()
    assert ManifestRepository._fallback_effective_at(parsed, {'remote_mtime': int(expected.timestamp())}) == expected
