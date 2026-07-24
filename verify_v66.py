from __future__ import annotations

import ast
import re
from email import policy
from email.parser import BytesParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VIEWS = ROOT / "search_service" / "mailarchive" / "views.py"
DETAIL = ROOT / "search_service" / "mailarchive" / "templates" / "mailarchive" / "detail.html"


def check_source() -> None:
    source = VIEWS.read_text(encoding="utf-8")
    ast.parse(source)
    assert "def _safe_url(" in source
    assert "@xframe_options_sameorigin\ndef body_html" in source
    template = DETAIL.read_text(encoding="utf-8")
    assert 'sandbox="allow-same-origin allow-scripts' in template
    assert 'data-tab="html" role="tab">내용</button>' in template


def check_eml(path: Path, expected_cid_images: int) -> None:
    with path.open("rb") as handle:
        msg = BytesParser(policy=policy.default).parse(handle)
    html_parts = []
    cid_images = 0
    for part in msg.walk():
        if part.is_multipart():
            continue
        if part.get_content_type() == "text/html":
            html_parts.append(part.get_content())
        if part.get_content_type().startswith("image/") and part.get("Content-ID"):
            cid_images += 1
    assert html_parts, f"HTML body missing: {path.name}"
    source = "\n".join(html_parts)
    assert "<iframe" not in source.lower()
    assert "127.0.0.1" not in source
    if expected_cid_images:
        refs = set(re.findall(r"cid:([^\s\"'<>]+)", source, re.I))
        assert len(refs) >= expected_cid_images
        assert cid_images >= expected_cid_images


if __name__ == "__main__":
    check_source()
    samples = [
        (ROOT.parent / "1784615663.077038.S=0006708152.001.shlee@ksnet.co.kr.eml", 0),
        (ROOT.parent / "1784613018.422779.S=0001079774.001.qufl323@ksnet.co.kr.eml", 6),
    ]
    for path, expected in samples:
        if path.exists():
            check_eml(path, expected)
    print("V6.6 verification: OK")
