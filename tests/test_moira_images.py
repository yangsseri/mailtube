from __future__ import annotations

from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs
import json

import pytest

from mailpull.moira_images import ImageCollectionError, MoiraImageCollector
from mailpull.parser import parse_eml


class _MoiraHandler(BaseHTTPRequestHandler):
    image = b"\x89PNG\r\n\x1a\nimage-data"

    def log_message(self, format, *args):
        return

    def do_GET(self):
        if self.path == "/home":
            body = b"ok"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/login":
            body = b'<html><form><input type="hidden" name="csrf" value="token"></form></html>'
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.startswith("/mail/44755/inline/"):
            cookie = self.headers.get("Cookie") or ""
            if "session=ok" not in cookie and "GOSSOcookie=json-session" not in cookie:
                self.send_response(403)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(self.image)))
            self.end_headers()
            self.wfile.write(self.image)
            return
        self.send_response(404)
        self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)

        if self.path == "/api/login":
            try:
                data = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                self.send_response(400)
                self.end_headers()
                return
            if (
                data.get("username") == "tester"
                and data.get("password") == "secret"
                and data.get("captcha") == ""
                and data.get("returnUrl") == ""
                and self.headers.get("X-Requested-With") == "XMLHttpRequest"
            ):
                body = json.dumps({"message": "OK", "code": "200", "data": {"redirect": "%2Fapp%2Fhome"}}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Set-Cookie", "GOSSOcookie=json-session; Path=/; SameSite=lax")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(403)
            self.end_headers()
            return

        if self.path != "/login":
            self.send_response(404)
            self.end_headers()
            return
        form = parse_qs(raw.decode("utf-8"))
        if form.get("userid") == ["tester"] and form.get("passwd") == ["secret"] and form.get("csrf") == ["token"]:
            self.send_response(302)
            self.send_header("Set-Cookie", "session=ok; Path=/")
            self.send_header("Location", "/home")
            self.end_headers()
            return
        self.send_response(403)
        self.end_headers()


@pytest.fixture()
def moira_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _MoiraHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()


def _collector(base_url: str) -> MoiraImageCollector:
    return MoiraImageCollector(
        base_url=base_url,
        username="tester",
        password="secret",
        auth_type="form",
        login_path="/login",
        username_field="userid",
        password_field="passwd",
        retry_count=1,
    )


def _json_collector(base_url: str) -> MoiraImageCollector:
    return MoiraImageCollector(
        base_url=base_url,
        username="tester",
        password="secret",
        auth_type="json",
        login_path="/api/login",
        username_field="username",
        password_field="password",
        extra_form="captcha=&returnUrl=",
        retry_count=1,
    )


def test_json_login_collects_image_with_gosso_cookie(moira_server: str):
    html = '<html><body><img src="/mail/44755/inline/?cid=json"></body></html>'
    collector = _json_collector(moira_server)
    collector.begin_message()
    rewritten, images = collector.rewrite_html(html)
    assert len(images) == 1
    assert images[0].payload == _MoiraHandler.image
    assert f"cid:{images[0].content_id}" in rewritten
    assert any(cookie.name == "GOSSOcookie" and cookie.value == "json-session" for cookie in collector.cookie_jar)
    events = collector.drain_events()
    assert len(events) == 1
    assert events[0].status == "success"


def test_form_login_collects_and_rewrites_image(moira_server: str):
    html = '<html><body><img src="/mail/44755/inline/?cid=abc"></body></html>'
    collector = _collector(moira_server)
    collector.begin_message()
    rewritten, images = collector.rewrite_html(html)
    assert len(images) == 1
    assert images[0].payload == _MoiraHandler.image
    assert images[0].content_type == "image/png"
    assert f"cid:{images[0].content_id}" in rewritten
    assert "/mail/44755/inline/" not in rewritten
    events = collector.drain_events()
    assert len(events) == 1
    assert events[0].status == "success"
    assert events[0].http_status == 200
    assert events[0].sha256


def test_parser_adds_fetched_image_as_forced_inline_attachment(tmp_path: Path, moira_server: str):
    msg = EmailMessage()
    msg["From"] = "sender@ksnet.co.kr"
    msg["To"] = "receiver@ksnet.co.kr"
    msg.set_content("fallback")
    msg.add_alternative(
        f'<html><body><img src="{moira_server}/mail/44755/inline/?cid=abc"></body></html>',
        subtype="html",
    )
    path = tmp_path / "remote-image.eml"
    path.write_bytes(msg.as_bytes())

    parsed = parse_eml(path, image_collector=_collector(moira_server))
    fetched = [item for item in parsed.attachments if item.force_store]
    assert len(fetched) == 1
    assert fetched[0].is_inline is True
    assert fetched[0].referenced_by_html is True
    assert fetched[0].payload == _MoiraHandler.image
    assert fetched[0].source_url and fetched[0].source_url.endswith("/mail/44755/inline/?cid=abc")
    assert f"cid:{fetched[0].content_id}" in (parsed.body_html or "")


def test_external_host_is_not_requested_or_rewritten(moira_server: str):
    html = '<img src="https://example.invalid/tracker.png">'
    collector = _collector(moira_server)
    collector.begin_message()
    rewritten, images = collector.rewrite_html(html)
    assert rewritten == html
    assert images == []


def test_same_host_non_image_is_recorded_but_mail_html_is_preserved(moira_server: str):
    collector = _collector(moira_server)
    collector.begin_message()
    original = '<img src="/login">'
    rewritten, images = collector.rewrite_html(original)
    assert rewritten == original
    assert images == []
    events = collector.drain_events()
    assert len(events) == 1
    assert events[0].status == "failed"
    assert events[0].http_status == 200
    assert "Expected image response" in (events[0].error_message or "")
