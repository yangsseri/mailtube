from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from pathlib import PurePosixPath
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse
from urllib.request import (
    HTTPBasicAuthHandler,
    HTTPPasswordMgrWithDefaultRealm,
    HTTPCookieProcessor,
    HTTPRedirectHandler,
    Request,
    build_opener,
    HTTPSHandler,
)
import json
import logging
import mimetypes
import re
import ssl
import time

LOG = logging.getLogger("mailpull")


class ImageCollectionError(RuntimeError):
    pass


@dataclass(frozen=True)
class ImageDownloadEvent:
    source_url: str
    status: str
    attempt_count: int
    http_status: int | None = None
    content_type: str | None = None
    size_bytes: int | None = None
    sha256: str | None = None
    content_id: str | None = None
    filename: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None


@dataclass(frozen=True)
class CollectedImage:
    source_url: str
    content_id: str
    content_type: str
    filename: str
    payload: bytes


class _HiddenInputParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.fields: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "input":
            return
        values = {str(k).lower(): (v or "") for k, v in attrs}
        if values.get("type", "").lower() == "hidden" and values.get("name"):
            self.fields[values["name"]] = values.get("value", "")


class _SameHostRedirectHandler(HTTPRedirectHandler):
    def __init__(self, allowed_netloc: str) -> None:
        super().__init__()
        self.allowed_netloc = allowed_netloc.lower()

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlparse(urljoin(req.full_url, newurl))
        if target.netloc.lower() != self.allowed_netloc:
            raise ImageCollectionError(f"Moira redirect to another origin was blocked: {target.netloc}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_IMG_SRC_RE = re.compile(
    r"(?P<prefix><img\b[^>]*?\bsrc\s*=\s*)(?P<quote>[\"']?)(?P<url>[^\s\"'>]+)(?P=quote)",
    re.IGNORECASE,
)


class MoiraImageCollector:
    """Authenticated collector for images referenced by archived Moira HTML.

    Only same-host URLs under ``base_url`` are requested.  Images that cannot be
    collected raise ImageCollectionError so the manifest remains parse_failed and
    can be retried by the normal parser job.
    """

    def __init__(
        self,
        *,
        base_url: str,
        username: str,
        password: str,
        auth_type: str = "form",
        login_path: str = "/",
        username_field: str = "id",
        password_field: str = "password",
        extra_form: str = "",
        verify_ssl: bool = True,
        timeout_seconds: int = 30,
        max_bytes: int = 20 * 1024 * 1024,
        retry_count: int = 3,
        retry_wait_seconds: float = 2.0,
    ) -> None:
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("MOIRA_BASE_URL must be an absolute http(s) URL")
        auth_type = auth_type.strip().lower()
        if auth_type not in {"form", "json", "basic"}:
            raise ValueError("MOIRA_AUTH_TYPE must be form, json, or basic")
        self.base_url = base_url.rstrip("/") + "/"
        self.allowed_host = parsed.hostname.lower()
        self.allowed_netloc = parsed.netloc.lower()
        self.username = username
        self.password = password
        self.auth_type = auth_type
        self.login_url = urljoin(self.base_url, login_path.lstrip("/"))
        self.username_field = username_field
        self.password_field = password_field
        self.extra_form = dict(parse_qsl(extra_form, keep_blank_values=True))
        self.timeout_seconds = max(1, int(timeout_seconds))
        self.max_bytes = max(1, int(max_bytes))
        self.retry_count = max(1, int(retry_count))
        self.retry_wait_seconds = max(0.0, float(retry_wait_seconds))
        self._logged_in = False
        self._cache: dict[str, CollectedImage] = {}
        self._events: list[ImageDownloadEvent] = []

        self.cookie_jar = CookieJar()
        handlers = [HTTPCookieProcessor(self.cookie_jar), _SameHostRedirectHandler(self.allowed_netloc)]
        if parsed.scheme == "https":
            context = ssl.create_default_context() if verify_ssl else ssl._create_unverified_context()
            handlers.append(HTTPSHandler(context=context))
        if auth_type == "basic":
            manager = HTTPPasswordMgrWithDefaultRealm()
            manager.add_password(None, self.base_url, username, password)
            handlers.append(HTTPBasicAuthHandler(manager))
        self.opener = build_opener(*handlers)
        LOG.info(
            "[MOIRA] Collector initialized base_url=%s auth_type=%s login_url=%s verify_ssl=%s timeout=%ss retries=%s max_bytes=%s",
            self.base_url.rstrip("/"),
            self.auth_type,
            self.login_url,
            verify_ssl,
            self.timeout_seconds,
            self.retry_count,
            self.max_bytes,
        )

    def begin_message(self) -> None:
        self._events.clear()

    def drain_events(self) -> list[ImageDownloadEvent]:
        events = list(self._events)
        self._events.clear()
        return events

    def _request(self, request: Request):
        request.add_header("User-Agent", "MailTube/6.6")
        request.add_header("Accept", "image/*,text/html;q=0.8,*/*;q=0.1")
        return self.opener.open(request, timeout=self.timeout_seconds)

    def _login(self) -> None:
        if self._logged_in or self.auth_type == "basic":
            self._logged_in = True
            return

        if self.auth_type == "json":
            LOG.info("[MOIRA] LOGIN START method=POST url=%s auth_type=json", self.login_url)
            form = dict(self.extra_form)
            form[self.username_field] = self.username
            form[self.password_field] = self.password
            form.setdefault("captcha", "")
            form.setdefault("returnUrl", "")
            payload = json.dumps(form, ensure_ascii=False).encode("utf-8")
            request = Request(self.login_url, data=payload, method="POST")
            request.add_header("Accept", "application/json, text/javascript, */*; q=0.01")
            request.add_header("Content-Type", "application/json")
            request.add_header("X-Requested-With", "XMLHttpRequest")
            request.add_header("Origin", self.base_url.rstrip("/"))
            request.add_header("Referer", urljoin(self.base_url, "login"))
            with self._request(request) as response:
                body = response.read(1024 * 1024)
                status = getattr(response, "status", None) or response.getcode()
                if status != 200:
                    raise ImageCollectionError(f"Moira JSON login failed: HTTP {status}")
                try:
                    result = json.loads(body.decode(response.headers.get_content_charset() or "utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ImageCollectionError("Moira JSON login returned an invalid JSON response") from exc
                if str(result.get("code", "")) != "200" or str(result.get("message", "")).upper() != "OK":
                    raise ImageCollectionError(
                        f"Moira JSON login failed: code={result.get('code')!r}, message={result.get('message')!r}"
                    )
            if not any(cookie.name == "GOSSOcookie" and cookie.value and cookie.value != "deleteMe" for cookie in self.cookie_jar):
                LOG.error("[MOIRA] LOGIN FAIL reason=GOSSOcookie_not_issued")
                raise ImageCollectionError("Moira JSON login failed: GOSSOcookie was not issued")
            LOG.info("[MOIRA] LOGIN OK http_status=200 response_code=%s cookie=GOSSOcookie", result.get("code"))
            self._logged_in = True
            return

        LOG.info("[MOIRA] LOGIN START method=form url=%s", self.login_url)
        hidden: dict[str, str] = {}
        try:
            with self._request(Request(self.login_url, method="GET")) as response:
                content_type = response.headers.get_content_type()
                if content_type == "text/html":
                    parser = _HiddenInputParser()
                    parser.feed(response.read(1024 * 1024).decode(response.headers.get_content_charset() or "utf-8", errors="replace"))
                    hidden.update(parser.fields)
        except (HTTPError, URLError, TimeoutError) as exc:
            LOG.debug("Moira login page GET failed; trying direct POST: %s", exc)

        form = dict(hidden)
        form.update(self.extra_form)
        form[self.username_field] = self.username
        form[self.password_field] = self.password
        payload = urlencode(form).encode("utf-8")
        request = Request(self.login_url, data=payload, method="POST")
        request.add_header("Content-Type", "application/x-www-form-urlencoded")
        with self._request(request) as response:
            response.read(1024 * 1024)
            status = getattr(response, "status", None) or response.getcode()
        LOG.info("[MOIRA] LOGIN OK auth_type=form http_status=%s", status)
        self._logged_in = True

    def _canonical_url(self, value: str) -> str | None:
        value = unescape(value.strip())
        lowered = value.lower()
        if not value or lowered.startswith(("cid:", "data:", "javascript:", "mailto:")):
            return None
        absolute = urljoin(self.base_url, value)
        parsed = urlparse(absolute)
        if parsed.scheme not in {"http", "https"}:
            return None
        if parsed.netloc.lower() != self.allowed_netloc:
            return None
        return absolute

    @staticmethod
    def _filename(url: str, content_type: str) -> str:
        name = PurePosixPath(urlparse(url).path).name
        if name and "." in name:
            return name[:255]
        extension = mimetypes.guess_extension(content_type) or ".bin"
        return (name or "inline-image")[:200] + extension

    def fetch(self, url: str) -> CollectedImage:
        canonical = self._canonical_url(url)
        if canonical is None:
            raise ImageCollectionError(f"Image URL is not an allowed Moira URL: {url}")
        cached = self._cache.get(canonical)
        if cached:
            LOG.info("[MOIRA] IMAGE CACHE HIT url=%s bytes=%s", canonical, len(cached.payload))
            self._events.append(ImageDownloadEvent(
                source_url=canonical,
                status="success",
                attempt_count=0,
                content_type=cached.content_type,
                size_bytes=len(cached.payload),
                sha256=sha256(cached.payload).hexdigest(),
                content_id=cached.content_id,
                filename=cached.filename,
                started_at=datetime.now(timezone.utc),
                finished_at=datetime.now(timezone.utc),
            ))
            return cached
        started_at = datetime.now(timezone.utc)
        LOG.info("[MOIRA] IMAGE START url=%s", canonical)
        try:
            self._login()
        except (HTTPError, URLError, TimeoutError, OSError, ImageCollectionError) as exc:
            message = f"Moira login failed before image collection: {canonical}: {exc}"
            self._events.append(ImageDownloadEvent(
                source_url=canonical,
                status="failed",
                attempt_count=1,
                http_status=exc.code if isinstance(exc, HTTPError) else None,
                content_type=exc.headers.get_content_type() if isinstance(exc, HTTPError) and exc.headers else None,
                error_message=message,
                started_at=started_at,
                finished_at=datetime.now(timezone.utc),
            ))
            raise ImageCollectionError(message) from exc

        last_error: Exception | None = None
        last_http_status: int | None = None
        last_content_type: str | None = None
        attempts = 0
        for attempt in range(1, self.retry_count + 1):
            attempts = attempt
            try:
                with self._request(Request(canonical, method="GET")) as response:
                    last_http_status = getattr(response, "status", None) or response.getcode()
                    content_type = (response.headers.get_content_type() or "").lower()
                    last_content_type = content_type or None
                    if not content_type.startswith("image/"):
                        raise ImageCollectionError(
                            f"Expected image response from {canonical}, got {content_type or 'unknown'}"
                        )
                    declared = response.headers.get("Content-Length")
                    if declared and int(declared) > self.max_bytes:
                        raise ImageCollectionError(f"Image exceeds MOIRA_IMAGE_MAX_BYTES: {declared}")
                    payload = response.read(self.max_bytes + 1)
                    if len(payload) > self.max_bytes:
                        raise ImageCollectionError(f"Image exceeds MOIRA_IMAGE_MAX_BYTES: {len(payload)}")
                    if not payload:
                        raise ImageCollectionError(f"Empty image response: {canonical}")
                content_id = "mailtube-remote-" + sha256(canonical.encode("utf-8")).hexdigest()[:24]
                filename = self._filename(canonical, content_type)
                digest = sha256(payload).hexdigest()
                image = CollectedImage(
                    source_url=canonical,
                    content_id=content_id,
                    content_type=content_type,
                    filename=filename,
                    payload=payload,
                )
                self._cache[canonical] = image
                self._events.append(ImageDownloadEvent(
                    source_url=canonical,
                    status="success",
                    attempt_count=attempt,
                    http_status=last_http_status,
                    content_type=content_type,
                    size_bytes=len(payload),
                    sha256=digest,
                    content_id=content_id,
                    filename=filename,
                    started_at=started_at,
                    finished_at=datetime.now(timezone.utc),
                ))
                return image
            except HTTPError as exc:
                last_http_status = exc.code
                last_content_type = exc.headers.get_content_type() if exc.headers else last_content_type
                last_error = exc
            except (URLError, TimeoutError, OSError, ImageCollectionError) as exc:
                last_error = exc
            if attempt < self.retry_count:
                time.sleep(self.retry_wait_seconds)
        message = f"Moira image collection failed: {canonical}: {last_error}"
        LOG.error(
            "[MOIRA] IMAGE FAIL http_status=%s content_type=%s attempts=%s url=%s error=%s",
            last_http_status,
            last_content_type,
            attempts,
            canonical,
            last_error,
        )
        self._events.append(ImageDownloadEvent(
            source_url=canonical,
            status="failed",
            attempt_count=attempts,
            http_status=last_http_status,
            content_type=last_content_type,
            error_message=message,
            started_at=started_at,
            finished_at=datetime.now(timezone.utc),
        ))
        raise ImageCollectionError(message)

    def rewrite_html(self, html: str) -> tuple[str, list[CollectedImage]]:
        collected: list[CollectedImage] = []
        seen_cids: set[str] = set()

        def replace(match: re.Match[str]) -> str:
            original = match.group("url")
            canonical = self._canonical_url(original)
            if canonical is None:
                return match.group(0)
            try:
                image = self.fetch(canonical)
            except ImageCollectionError as exc:
                LOG.warning("Moira inline image was left unchanged: %s", exc)
                return match.group(0)
            if image.content_id not in seen_cids:
                seen_cids.add(image.content_id)
                collected.append(image)
            quote = match.group("quote") or '"'
            return f'{match.group("prefix")}{quote}cid:{image.content_id}{quote}'

        return _IMG_SRC_RE.sub(replace, html), collected
