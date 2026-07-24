from email.message import EmailMessage
from pathlib import Path

from mailpull.parser import parse_eml


def test_parser_nul_thread_and_attachment_hash(tmp_path: Path):
    msg = EmailMessage()
    msg["From"] = "sender@ksnet.co.kr"
    msg["To"] = "receiver@ksnet.co.kr"
    msg["Subject"] = "Test\x00 subject"
    msg["Message-ID"] = "<child@example>"
    msg["In-Reply-To"] = "<root@example>"
    msg["References"] = "<root@example>"
    msg.set_content("body\x00 text")
    msg.add_attachment(b"same data", maintype="application", subtype="octet-stream", filename="a.bin")
    path = tmp_path / "sample.eml"
    path.write_bytes(msg.as_bytes())
    parsed = parse_eml(path)
    assert "\x00" not in (parsed.subject or "")
    assert "\x00" not in (parsed.body_text or "")
    assert parsed.thread_key
    assert parsed.attachments[0].sha256
    assert parsed.attachments[0].payload == b"same data"


def test_parser_classifies_cid_image_as_inline(tmp_path: Path):
    msg = EmailMessage()
    msg["From"] = "sender@ksnet.co.kr"
    msg["To"] = "receiver@example.com"
    msg.set_content("fallback")
    msg.add_alternative('<html><body><img src="cid:main-image"></body></html>', subtype="html")
    html_part = msg.get_payload()[1]
    html_part.add_related(b"image bytes", maintype="image", subtype="png", cid="<main-image>", filename="company-ci.png")
    path = tmp_path / "cid.eml"
    path.write_bytes(msg.as_bytes())
    parsed = parse_eml(path)
    image = next(a for a in parsed.attachments if a.content_type == "image/png")
    assert image.content_id == "main-image"
    assert image.is_inline is True
    assert image.referenced_by_html is True


def test_parser_keeps_real_attachment_visible(tmp_path: Path):
    msg = EmailMessage()
    msg["From"] = "sender@ksnet.co.kr"
    msg["To"] = "receiver@example.com"
    msg.set_content("body")
    msg.add_attachment(b"pdf data", maintype="application", subtype="pdf", filename="report.pdf")
    path = tmp_path / "attachment.eml"
    path.write_bytes(msg.as_bytes())
    parsed = parse_eml(path)
    item = parsed.attachments[0]
    assert item.content_disposition == "attachment"
    assert item.is_inline is False
    assert item.referenced_by_html is False
