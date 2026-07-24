from pathlib import Path
import importlib.util
import sys

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "search_service"
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))

from mailarchive.views import _safe_url, _sanitized_document


def test_cid_rewritten_to_local_url():
    mapping = {"cid:abc-123": "/mail/7/inline/?cid=abc-123"}
    assert _safe_url("CID:ABC-123", image=True, resource_map=mapping) == "/mail/7/inline/?cid=abc-123"


def test_remote_image_blocked_in_closed_network_mode():
    assert _safe_url("https://example.com/a.png", image=True, resource_map={}, allow_external=False) == ""


def test_local_image_and_data_image_allowed():
    assert _safe_url("/mail/7/inline/?cid=x", image=True, resource_map={}) == "/mail/7/inline/?cid=x"
    assert _safe_url("data:image/png;base64,AAAA", image=True, resource_map={}).startswith("data:image/png")


def test_sanitized_document_rewrites_cid_and_removes_iframe():
    doc = _sanitized_document(
        '<p>본문</p><img src="cid:abc"><iframe src="http://127.0.0.1:8000"></iframe>',
        {"cid:abc": "/mail/1/inline/?cid=abc"},
    )
    assert '/mail/1/inline/?cid=abc' in doc
    assert '<iframe' not in doc
    assert '127.0.0.1:8000' not in doc
