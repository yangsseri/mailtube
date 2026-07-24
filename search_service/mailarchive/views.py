from __future__ import annotations

import html
import mimetypes
import re
from email import policy
from email.header import decode_header, make_header
from email.message import Message
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urlencode

from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import DateTimeField, F, Q
from django.db.models.functions import Coalesce, Lower
from django.http import FileResponse, Http404, HttpResponse
from django.db import connection
from django.contrib import messages
from django.shortcuts import get_object_or_404, render, redirect
from django.urls import reverse
from django.views.decorators.clickjacking import xframe_options_sameorigin

from .audit import write_audit
from .models import (
    MailAccountMaster,
    MailAttachmentBlob,
    MailAttachmentMetadata,
    MailMessageMetadata,
    MailSearchAudit,
)

PAGE_SIZE_OPTIONS = (20, 50, 100, 200)
COMPANY_DOMAIN = "ksnet.co.kr"
ALLOWED_TAGS = {
    "a", "abbr", "address", "article", "aside", "b", "blockquote", "br", "caption", "center",
    "code", "col", "colgroup", "dd", "del", "details", "div", "dl", "dt", "em", "figcaption",
    "figure", "font", "footer", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "i",
    "img", "ins", "kbd", "li", "main", "mark", "ol", "p", "pre", "q", "s", "section", "small",
    "span", "strike", "strong", "sub", "summary", "sup", "table", "tbody", "td", "tfoot", "th",
    "thead", "tr", "tt", "u", "ul", "html", "head", "body", "style", "svg", "math",
}
VOID_TAGS = {"br", "hr", "img", "col"}
DROP_CONTENT_TAGS = {
    "script", "iframe", "object", "embed", "form", "textarea", "select", "option",
}
GLOBAL_ATTRS = {
    "class", "id", "title", "dir", "lang", "align", "valign", "width", "height", "colspan", "rowspan",
    "cellpadding", "cellspacing", "border", "bgcolor", "color", "face", "size", "style",
}
TAG_ATTRS = {
    "a": {"href", "target", "name", "rel"},
    "img": {"src", "alt", "loading"},
    "table": {"summary"}, "td": {"nowrap"}, "th": {"nowrap"},
}
DANGEROUS_CSS = re.compile(
    r"(?:expression\s*\(|javascript\s*:|vbscript\s*:|behavior\s*:|-moz-binding|url\s*\(\s*['\"]?\s*(?:https?:|//))",
    re.I,
)
CID_REFERENCE_RE = re.compile(r"cid:\s*([^\s\"'<>]+)", re.I)


def _safe_url(value: str, *, image: bool, resource_map: dict[str, str], allow_external: bool = False) -> str:
    """Return a browser-safe URL for archived mail HTML.

    CID/mailpart references are rewritten to authenticated local Django endpoints.
    Remote URLs are blocked in closed-network mode.  Only image data URLs are
    allowed, and local absolute paths remain same-origin.
    """
    raw = html.unescape((value or "").strip())
    if not raw:
        return ""
    lowered = raw.lower()

    # Resource map lookups are case-insensitive for CID values.
    lookup = {str(k).lower(): v for k, v in (resource_map or {}).items()}
    if lowered in lookup:
        return lookup[lowered]
    if lowered.startswith("cid:"):
        normalized = "cid:" + _normalize_cid(raw[4:])
        return lookup.get(normalized, "")
    if lowered.startswith("mailpart:"):
        return lookup.get(lowered, "")

    if lowered.startswith("data:"):
        if image and re.match(r"^data:image/(?:png|gif|jpe?g|webp|bmp|svg\+xml);base64,", lowered):
            return raw
        return ""
    if lowered.startswith(("javascript:", "vbscript:", "file:", "ftp:")):
        return ""
    if lowered.startswith(("http://", "https://", "//")):
        return raw if allow_external else ""
    if lowered.startswith("mailto:"):
        return raw if not image else ""
    if lowered.startswith("#"):
        return raw if not image else ""
    if raw.startswith("/"):
        return raw

    # Relative links/images are unsafe because the original mail base URL is not
    # known.  Do not accidentally request a Django-relative path.
    return ""


def _audit(request, action, message_id=None, attachment_id=None, params=None, result="SUCCESS", detail=None):
    write_audit(
        request, action, message_id=message_id, attachment_id=attachment_id,
        params=params, result=result, detail=detail,
    )


def _safe_page_size(raw_value):
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        return 50
    return value if value in PAGE_SIZE_OPTIONS else 50


def _page_window(page, radius=2):
    start = max(1, page.number - radius)
    end = min(page.paginator.num_pages, page.number + radius)
    if end - start < radius * 2:
        if start == 1:
            end = min(page.paginator.num_pages, 1 + radius * 2)
        elif end == page.paginator.num_pages:
            start = max(1, end - radius * 2)
    return range(start, end + 1)


def _eml_path(message: MailMessageMetadata) -> Path:
    return Path(message.manifest.local_path or "")


def _parse_eml(message: MailMessageMetadata) -> Message | None:
    path = _eml_path(message)
    if not path.is_file():
        return None
    with path.open("rb") as handle:
        return BytesParser(policy=policy.default).parse(handle)


def _part_text(part: Message) -> str:
    try:
        value = part.get_content()
        return value if isinstance(value, str) else str(value)
    except Exception:
        payload = part.get_payload(decode=True) or b""
        charset = part.get_content_charset() or "utf-8"
        try:
            return payload.decode(charset, errors="replace")
        except LookupError:
            return payload.decode("utf-8", errors="replace")


def _normalize_cid(value: str | None) -> str:
    return (value or "").strip().strip("<>").lower()


def _extract_bodies(parsed: Message | None) -> tuple[str, str]:
    if parsed is None:
        return "", ""
    html_body = ""
    text_body = ""
    for part in parsed.walk():
        if part.is_multipart() or part.get_content_disposition() == "attachment":
            continue
        content_type = part.get_content_type().lower()
        if content_type == "text/html" and not html_body:
            html_body = _part_text(part)
        elif content_type == "text/plain" and not text_body:
            text_body = _part_text(part)
    return html_body, text_body


def _referenced_cids(source: str) -> set[str]:
    return {_normalize_cid(match.group(1)) for match in CID_REFERENCE_RE.finditer(source or "")}


def _image_parts(parsed: Message | None) -> list[Message]:
    if parsed is None:
        return []
    return [
        part for part in parsed.walk()
        if not part.is_multipart() and part.get_content_type().lower().startswith("image/")
        and (part.get_payload(decode=True) or b"")
    ]


def _synthetic_image_body(parsed: Message | None) -> str:
    """Render image-only messages even when the sender omitted a text/html wrapper."""
    images = _image_parts(parsed)
    if not images:
        return ""
    items = []
    for index, part in enumerate(images, 1):
        cid = _normalize_cid(part.get("Content-ID"))
        if cid:
            src = "cid:" + cid
        else:
            src = "mailpart:" + str(index)
        alt = _decoded_filename(part.get_filename()) or f"메일 이미지 {index}"
        items.append(f'<div class="image-mail-item"><img src="{html.escape(src, quote=True)}" alt="{html.escape(alt, quote=True)}"></div>')
    return '<div class="image-mail-body">' + "".join(items) + "</div>"


def _inline_url_map(parsed: Message | None, message_id: int, attachments=None) -> dict[str, str]:
    result: dict[str, str] = {}
    base = reverse("mailarchive:inline_image", args=[message_id])
    if parsed is not None:
        image_index = 0
        for part in parsed.walk():
            if part.is_multipart() or not part.get_content_type().lower().startswith("image/"):
                continue
            image_index += 1
            cid = _normalize_cid(part.get("Content-ID"))
            if cid:
                result["cid:" + cid] = base + "?" + urlencode({"cid": cid})
            result["mailpart:" + str(image_index)] = base + "?" + urlencode({"part": image_index})
    for attachment in attachments or []:
        cid = _normalize_cid(attachment.content_id)
        if cid and (attachment.content_type or "").lower().startswith("image/"):
            result["cid:" + cid] = base + "?" + urlencode({"cid": cid})
    return result


def _safe_style(value: str) -> str:
    """Preserve ordinary mail layout CSS while removing executable or external-image CSS."""
    declarations = []
    for declaration in (value or "").split(";"):
        if ":" not in declaration:
            continue
        prop, val = declaration.split(":", 1)
        prop = prop.strip().lower()
        val = val.strip()
        if not re.fullmatch(r"[-a-z0-9]+", prop):
            continue
        if re.search(r"(?:expression\s*\(|javascript\s*:|vbscript\s*:|behavior\s*:|-moz-binding)", val, re.I):
            continue
        # Closed-network mode: do not let CSS fetch remote background/list images.
        val = re.sub(r"url\s*\(\s*(['\"]?)(?:https?:)?//.*?\1\s*\)", "none", val, flags=re.I)
        declarations.append(f"{prop}:{val}")
    return ";".join(declarations)


class _MailHtmlSanitizer(HTMLParser):
    def __init__(self, resource_map: dict[str, str], keyword: str = "", allow_external: bool = False):
        super().__init__(convert_charrefs=True)
        self.resource_map = resource_map
        self.keyword = keyword[:200]
        self.allow_external = allow_external
        self.output: list[str] = []
        self.drop_depth = 0
        self.blocked_external_images = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in DROP_CONTENT_TAGS:
            self.drop_depth += 1
            return
        if self.drop_depth or tag not in ALLOWED_TAGS:
            return
        clean_attrs = []
        permitted = GLOBAL_ATTRS | TAG_ATTRS.get(tag, set())
        original_src = ""
        for name, value in attrs:
            name = name.lower()
            if name.startswith("on") or name not in permitted or value is None:
                continue
            if name == "style":
                value = _safe_style(value)
                if not value:
                    continue
            elif name == "href":
                value = _safe_url(value, image=False, resource_map=self.resource_map, allow_external=self.allow_external)
                if not value:
                    continue
            elif name == "src":
                original_src = value
                value = _safe_url(value, image=True, resource_map=self.resource_map, allow_external=self.allow_external)
                if not value:
                    if original_src.lower().startswith(("http://", "https://", "//")):
                        self.blocked_external_images += 1
                    continue
            clean_attrs.append((name, value))
        if tag == "a":
            clean_attrs = [(n, v) for n, v in clean_attrs if n not in {"target", "rel"}]
            clean_attrs.extend([("target", "_blank"), ("rel", "noopener noreferrer")])
        if tag == "img":
            clean_attrs.append(("loading", "lazy"))
            clean_attrs.append(("class", "mail-body-image"))
            if not any(name == "src" for name, _ in clean_attrs):
                return
        attrs_text = "".join(f' {n}="{html.escape(v, quote=True)}"' for n, v in clean_attrs)
        self.output.append(f"<{tag}{attrs_text}>")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in DROP_CONTENT_TAGS:
            if self.drop_depth:
                self.drop_depth -= 1
            return
        if not self.drop_depth and tag in ALLOWED_TAGS and tag not in VOID_TAGS:
            self.output.append(f"</{tag}>")

    def handle_data(self, data):
        if self.drop_depth:
            return
        escaped = html.escape(data)
        if self.keyword:
            pattern = re.compile(re.escape(html.escape(self.keyword)), re.I)
            escaped = pattern.sub(lambda m: f"<mark>{m.group(0)}</mark>", escaped)
        self.output.append(escaped)

    def handle_entityref(self, name):
        if not self.drop_depth:
            self.output.append(f"&{name};")

    def handle_charref(self, name):
        if not self.drop_depth:
            self.output.append(f"&#{name};")


def _sanitized_document(body_html: str, resource_map: dict[str, str], keyword: str = "", allow_external: bool = False) -> str:
    sanitizer = _MailHtmlSanitizer(resource_map, keyword, allow_external)
    sanitizer.feed(body_html or "")
    sanitizer.close()
    content = "".join(sanitizer.output)
    blocked_notice = ""
    if sanitizer.blocked_external_images:
        blocked_notice = f'<div class="external-warning">외부 이미지 {sanitizer.blocked_external_images}개가 차단되었습니다. 폐쇄망 정책에 따라 원격 요청 없이 숨겼습니다.</div>'
    return f'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
html,body{{margin:0;padding:0;background:#fff;color:#1f2937;font-family:'Malgun Gothic',Arial,sans-serif;font-size:14px;line-height:1.65;overflow-wrap:anywhere}}
body{{padding:22px}}table{{border-collapse:collapse;max-width:100%!important}}td,th{{max-width:100%;vertical-align:top}}img.mail-body-image{{max-width:100%!important;height:auto!important;cursor:zoom-in}}pre{{white-space:pre-wrap}}blockquote{{margin:12px 0;padding-left:14px;border-left:3px solid #cfd8e3;color:#475467}}a{{color:#2166d1}}mark{{background:#fff0a6;padding:0 2px}}.external-warning{{padding:10px 12px;margin-bottom:12px;border:1px solid #efd58d;background:#fff8dc;color:#795b00;border-radius:7px}}.image-mail-body{{text-align:center}}.image-mail-item{{margin:0 auto 18px}}#lightbox{{display:none;position:fixed;inset:0;z-index:9999;background:rgba(0,0,0,.88);padding:24px;align-items:center;justify-content:center}}#lightbox.open{{display:flex}}#lightbox img{{max-width:96vw;max-height:90vh;object-fit:contain;cursor:zoom-out}}#lightbox button{{position:fixed;right:22px;top:16px;border:0;border-radius:50%;width:42px;height:42px;background:#fff;font-size:24px;cursor:pointer}}
</style></head><body>{blocked_notice}{content}<div id="lightbox" aria-hidden="true"><button type="button" aria-label="닫기">×</button><img alt="확대 이미지"></div>
<script>(function(){{var box=document.getElementById('lightbox'),big=box.querySelector('img');document.querySelectorAll('img.mail-body-image').forEach(function(img){{img.addEventListener('click',function(){{big.src=img.src;box.classList.add('open');box.setAttribute('aria-hidden','false');}});}});function close(){{box.classList.remove('open');box.setAttribute('aria-hidden','true');big.removeAttribute('src');}}box.addEventListener('click',close);box.querySelector('button').addEventListener('click',close);document.addEventListener('keydown',function(e){{if(e.key==='Escape')close();}});}})();</script></body></html>'''


def _decoded_filename(value):
    try:
        return str(make_header(decode_header(value))) if value else None
    except Exception:
        return value


def _stored_parts(parsed: Message | None) -> list[Message]:
    if parsed is None:
        return []
    parts = []
    for part in parsed.walk():
        if part.is_multipart():
            continue
        content_type = part.get_content_type().lower()
        if part.get_content_disposition() == "attachment" or part.get_filename() or part.get("Content-ID") or content_type not in {"text/plain", "text/html"}:
            parts.append(part)
    return parts


def _attachment_payload(message, attachment):
    blob = MailAttachmentBlob.objects.filter(pk=attachment.sha256).first() if attachment.sha256 else None
    if blob and blob.storage_path and Path(blob.storage_path).is_file():
        return Path(blob.storage_path).read_bytes()
    parsed = _parse_eml(message)
    parts = _stored_parts(parsed)
    index = attachment.sequence_no - 1
    if index < 0 or index >= len(parts):
        raise Http404("Attachment not found in EML")
    return parts[index].get_payload(decode=True) or b""


def _account_name_map(addresses: list[str]) -> dict[str, str]:
    internal = {a.lower() for a in addresses if a and a.lower().endswith("@" + COMPANY_DOMAIN)}
    if not internal:
        return {}
    rows = (MailAccountMaster.objects.exclude(email_address__isnull=True)
            .annotate(email_lower=Lower("email_address"))
            .filter(email_lower__in=internal)
            .order_by("email_lower", "-id")
            .values("email_lower", "employee_name"))
    result = {}
    for row in rows:
        email_address = row["email_lower"]
        if email_address not in result and row["employee_name"]:
            result[email_address] = row["employee_name"]
    return result


def _format_addresses(addresses: list[str], names: dict[str, str]) -> list[str]:
    result = []
    for address in addresses or []:
        name = names.get(address.lower())
        result.append(f"{name} ({address})" if name else address)
    return result


def _decorate_messages(messages):
    addresses = []
    for message in messages:
        addresses.extend(message.mail_from or [])
        addresses.extend(message.mail_to or [])
    names = _account_name_map(addresses)
    for message in messages:
        message.from_display = _format_addresses(message.mail_from or [], names)
        message.to_display = _format_addresses(message.mail_to or [], names)


def _visible_attachments(message: MailMessageMetadata, parsed: Message | None, attachments):
    source_html, _ = _extract_bodies(parsed)
    source_html = message.body_html or source_html or ""
    referenced = _referenced_cids(source_html)
    visible = []
    inline = []
    for attachment in attachments:
        cid = _normalize_cid(attachment.content_id)
        is_inline = bool(
            attachment.is_inline or attachment.referenced_by_html or
            (cid and cid in referenced) or
            (attachment.content_disposition == "inline" and (attachment.content_type or "").startswith("image/"))
        )
        (inline if is_inline else visible).append(attachment)
    return visible, inline


@staff_member_required
def audit_log(request):
    if request.user.get_username().lower() != "ad1994" and not request.user.is_superuser:
        _audit(request, "audit_denied", result="FAILURE")
        raise PermissionDenied("감사로그 조회 권한이 없습니다.")

    qs = MailSearchAudit.objects.order_by("-created_at", "-id")
    username = request.GET.get("username", "").strip()
    action = request.GET.get("action", "").strip()
    result = request.GET.get("result", "").strip()
    from_date = request.GET.get("from_date", "").strip()
    to_date = request.GET.get("to_date", "").strip()
    if username:
        qs = qs.filter(username__icontains=username)
    if action:
        qs = qs.filter(action=action)
    if result:
        qs = qs.filter(result=result)
    if from_date:
        qs = qs.filter(created_at__date__gte=from_date)
    if to_date:
        qs = qs.filter(created_at__date__lte=to_date)

    page_size = _safe_page_size(request.GET.get("page_size"))
    paginator = Paginator(qs, page_size)
    page = paginator.get_page(request.GET.get("page"))
    preserved = request.GET.copy(); preserved.pop("page", None)
    actions = list(MailSearchAudit.objects.order_by("action").values_list("action", flat=True).distinct())
    _audit(request, "audit_view", params={k: v for k, v in request.GET.items() if k != "page"})
    return render(request, "mailarchive/audit_log.html", {
        "page": page, "page_size": page_size, "page_size_options": PAGE_SIZE_OPTIONS,
        "page_window": _page_window(page), "query_string": preserved.urlencode(),
        "actions": actions,
        "filters": {"username": username, "action": action, "result": result, "from_date": from_date, "to_date": to_date},
    })


@login_required
def search(request):
    qs = (MailMessageMetadata.objects.select_related("manifest")
          .annotate(_sort_mail_at=Coalesce(F("effective_mail_at"), F("received_at"), F("sent_at"), output_field=DateTimeField()))
          .order_by("-_sort_mail_at", "-id"))
    transfer_type = request.GET.get("transfer_type", "")
    if transfer_type == "internal": qs = qs.filter(is_internal=True)
    elif transfer_type == "external": qs = qs.filter(is_internal=False)
    direction = request.GET.get("direction", "")
    if direction in {"sent", "received", "unknown"}: qs = qs.filter(mail_direction=direction)
    from_date = request.GET.get("from_date", "").strip()
    to_date = request.GET.get("to_date", "").strip()
    if from_date: qs = qs.filter(_sort_mail_at__date__gte=from_date)
    if to_date: qs = qs.filter(_sort_mail_at__date__lte=to_date)
    employee = request.GET.get("employee", "").strip()
    if employee:
        qs = qs.filter(Q(employee_name__icontains=employee) | Q(employee_number__icontains=employee) | Q(mailbox_address__icontains=employee))
    keyword_target = request.GET.get("keyword_target", "subject")
    keyword = request.GET.get("keyword", "").strip()
    if keyword:
        if keyword_target == "body": qs = qs.filter(Q(body_text__icontains=keyword) | Q(body_html__icontains=keyword))
        elif keyword_target == "attachment": qs = qs.filter(mailattachmentmetadata__filename__icontains=keyword).distinct()
        else:
            keyword_target = "subject"; qs = qs.filter(subject__icontains=keyword)
    page_size = _safe_page_size(request.GET.get("page_size"))
    has_search = any(request.GET.get(key) for key in ("transfer_type", "direction", "from_date", "to_date", "employee", "keyword"))
    if has_search: _audit(request, "search", params={k: v for k, v in request.GET.items() if k != "page"})
    paginator = Paginator(qs, page_size)
    page = paginator.get_page(request.GET.get("page"))
    _decorate_messages(list(page.object_list))
    if not has_search:
        _audit(request, "list_view", params={"page": request.GET.get("page", "1"), "page_size": page_size})
    preserved = request.GET.copy(); preserved.pop("page", None)
    return render(request, "mailarchive/search.html", {
        "page": page, "page_size": page_size, "page_size_options": PAGE_SIZE_OPTIONS,
        "page_window": _page_window(page), "query_string": preserved.urlencode(), "has_search": has_search,
        "filters": {"transfer_type": transfer_type, "direction": direction, "from_date": from_date, "to_date": to_date, "employee": employee, "keyword_target": keyword_target, "keyword": keyword},
    })


@login_required
def detail(request, pk):
    message = get_object_or_404(MailMessageMetadata.objects.select_related("manifest"), pk=pk)
    all_attachments = list(MailAttachmentMetadata.objects.filter(message_metadata_id=pk).order_by("sequence_no"))
    parsed = _parse_eml(message)
    attachments, inline_attachments = _visible_attachments(message, parsed, all_attachments)
    thread = MailMessageMetadata.objects.filter(thread_key=message.thread_key).order_by("effective_mail_at") if message.thread_key else []
    fallback_html, fallback_text = _extract_bodies(parsed)
    synthetic_html = _synthetic_image_body(parsed) if not (fallback_html or message.body_html or message.body_text or fallback_text) else ""
    body_html_available = bool((message.body_html or fallback_html or synthetic_html).strip())
    body_text = (message.body_text or fallback_text or "").strip()
    headers = [(key, str(value)) for key, value in parsed.items()] if parsed is not None else []
    all_addresses = (message.mail_from or []) + (message.mail_to or []) + (message.mail_cc or []) + (message.mail_bcc or [])
    names = _account_name_map(all_addresses)
    address_display = {
        "from": _format_addresses(message.mail_from, names), "to": _format_addresses(message.mail_to, names),
        "cc": _format_addresses(message.mail_cc, names), "bcc": _format_addresses(message.mail_bcc, names),
    }
    keyword = request.GET.get("q", "").strip()
    _audit(request, "view", message_id=pk)
    return render(request, "mailarchive/detail.html", {
        "message": message, "attachments": attachments, "inline_attachments": inline_attachments,
        "thread": thread, "body_html_available": body_html_available, "body_text": body_text,
        "headers": headers, "eml_available": _eml_path(message).is_file(), "keyword": keyword,
        "address_display": address_display,
    })


@login_required
@xframe_options_sameorigin
def body_html(request, pk):
    message = get_object_or_404(MailMessageMetadata.objects.select_related("manifest"), pk=pk)
    parsed = _parse_eml(message)
    fallback_html, fallback_text = _extract_bodies(parsed)
    source = (message.body_html or fallback_html or "").strip()
    if not source and not (message.body_text or fallback_text):
        source = _synthetic_image_body(parsed)
    if not source and (message.body_text or fallback_text):
        source = "<pre>" + html.escape(message.body_text or fallback_text) + "</pre>"
    allow_external = False
    document = _sanitized_document(source or "<p>본문이 없습니다.</p>", _inline_url_map(parsed, pk, MailAttachmentMetadata.objects.filter(message_metadata_id=pk)), request.GET.get("q", ""), allow_external)
    response = HttpResponse(document, content_type="text/html; charset=utf-8")
    img_sources = "'self' data:" + (" https: http:" if allow_external else "")
    response["Content-Security-Policy"] = f"default-src 'none'; img-src {img_sources}; style-src 'unsafe-inline'; script-src 'unsafe-inline'; font-src data:; base-uri 'none'; form-action 'none'; frame-ancestors 'self'"
    response["X-Content-Type-Options"] = "nosniff"
    response["Referrer-Policy"] = "no-referrer"
    _audit(request, "view_html", message_id=pk)
    return response


@login_required
def inline_image(request, pk):
    message = get_object_or_404(MailMessageMetadata.objects.select_related("manifest"), pk=pk)
    parsed = _parse_eml(message)
    requested_cid = _normalize_cid(request.GET.get("cid"))
    if requested_cid:
        stored = (MailAttachmentMetadata.objects
                  .filter(message_metadata_id=pk, content_id__iexact=requested_cid, content_type__istartswith="image/")
                  .order_by("sequence_no").first())
        if stored is not None:
            payload = _attachment_payload(message, stored)
            response = HttpResponse(payload, content_type=stored.content_type or "application/octet-stream")
            response["Content-Disposition"] = "inline"
            response["Cache-Control"] = "private, max-age=3600"
            response["X-Content-Type-Options"] = "nosniff"
            _audit(request, "view_inline", message_id=pk, attachment_id=stored.id)
            return response
    if parsed is None:
        raise Http404("Original EML file not found")
    try:
        requested_part = int(request.GET.get("part", "0"))
    except ValueError:
        requested_part = 0
    image_index = 0
    selected = None
    for part in parsed.walk():
        if part.is_multipart() or not part.get_content_type().lower().startswith("image/"):
            continue
        image_index += 1
        if requested_cid and _normalize_cid(part.get("Content-ID")) == requested_cid:
            selected = part; break
        if requested_part and image_index == requested_part:
            selected = part; break
    if selected is None:
        raise Http404("Inline image not found")
    payload = selected.get_payload(decode=True) or b""
    response = HttpResponse(payload, content_type=selected.get_content_type() or "application/octet-stream")
    response["Content-Disposition"] = "inline"
    response["Cache-Control"] = "private, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    _audit(request, "view_inline", message_id=pk)
    return response


@login_required
def mime_source(request, pk):
    message = get_object_or_404(MailMessageMetadata.objects.select_related("manifest"), pk=pk)
    path = _eml_path(message)
    if not path.is_file(): raise Http404("Original EML file not found")
    raw = path.read_bytes().decode("utf-8", errors="replace")
    _audit(request, "view_mime", message_id=pk)
    response = HttpResponse(raw, content_type="text/plain; charset=utf-8")
    response["Content-Disposition"] = "inline"; response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
def download_eml(request, pk):
    message = get_object_or_404(MailMessageMetadata.objects.select_related("manifest"), pk=pk)
    path = _eml_path(message)
    if not path.is_file(): raise Http404("Original EML file not found")
    _audit(request, "download_eml", message_id=pk)
    return FileResponse(path.open("rb"), as_attachment=True, filename=path.name, content_type="message/rfc822")


@login_required
def download_attachment(request, pk, attachment_id):
    message = get_object_or_404(MailMessageMetadata.objects.select_related("manifest"), pk=pk)
    attachment = get_object_or_404(MailAttachmentMetadata, pk=attachment_id, message_metadata_id=pk)
    payload = _attachment_payload(message, attachment)
    filename = attachment.filename or f"attachment-{attachment.sequence_no}"
    response = HttpResponse(payload, content_type=attachment.content_type or "application/octet-stream")
    response["Content-Disposition"] = "attachment; filename*=UTF-8''" + quote(filename)
    response["X-Content-Type-Options"] = "nosniff"
    _audit(request, "download_attachment", message_id=pk, attachment_id=attachment_id)
    return response


@login_required
def preview_attachment(request, pk, attachment_id):
    message = get_object_or_404(MailMessageMetadata.objects.select_related("manifest"), pk=pk)
    attachment = get_object_or_404(MailAttachmentMetadata, pk=attachment_id, message_metadata_id=pk)
    content_type = (attachment.content_type or mimetypes.guess_type(attachment.filename or "")[0] or "application/octet-stream").lower()
    if not (content_type.startswith("image/") or content_type == "application/pdf" or content_type.startswith("text/")):
        raise Http404("Preview is available only for PDF, image, and text attachments")
    payload = _attachment_payload(message, attachment)
    response = HttpResponse(payload, content_type=content_type)
    response["Content-Disposition"] = "inline; filename*=UTF-8''" + quote(attachment.filename or "preview")
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; sandbox"
    _audit(request, "preview_attachment", message_id=pk, attachment_id=attachment_id)
    return response


# ---------------------------------------------------------------------------
# MailTube V7 operations center
# ---------------------------------------------------------------------------
def _admin_required(request):
    return bool(request.user.is_superuser or request.user.username == "ad1994")


def _dictfetchall(cursor):
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def operations_home(request):
    if not _admin_required(request):
        return HttpResponse("관리자 권한이 필요합니다.", status=403)
    with connection.cursor() as cur:
        cur.execute("""
            SELECT
              count(*) FILTER (WHERE status='parsed') AS parsed,
              count(*) FILTER (WHERE status='parse_failed') AS parse_failed,
              count(*) FILTER (WHERE integrity_status='mismatch') AS mismatch,
              count(*) FILTER (WHERE status IN ('downloaded','pending')) AS waiting
            FROM mail_transfer_manifest
        """)
        summary = _dictfetchall(cur)[0]
        cur.execute("""
            SELECT count(*) AS total_refs,
                   count(DISTINCT source_url) AS unique_urls,
                   count(DISTINCT sha256) FILTER (WHERE sha256 IS NOT NULL) AS unique_hashes,
                   count(*) FILTER (WHERE status='success') AS successful,
                   count(*) FILTER (WHERE status='failed') AS failed,
                   coalesce(sum(size_bytes) FILTER (WHERE status='success'),0) AS downloaded_bytes
              FROM mail_inline_download
        """)
        images = _dictfetchall(cur)[0]
    _audit(request, "OPERATIONS_HOME")
    return render(request, "mailarchive/operations_home.html", {"summary":summary,"images":images})


def parse_failures(request):
    if not _admin_required(request):
        return HttpResponse("관리자 권한이 필요합니다.", status=403)
    q=(request.GET.get("q") or "").strip()
    category=(request.GET.get("category") or "").strip()
    where=["status='parse_failed'"]
    params=[]
    if q:
        where.append("(remote_path ILIKE %s OR local_path ILIKE %s OR parse_error ILIKE %s)")
        params += [f"%{q}%"]*3
    category_sql={
      "unicode_url":"parse_error ILIKE '%%ascii%%codec%%encode%%'",
      "missing_file":"parse_error ILIKE '%%does not exist%%' OR parse_error ILIKE '%%FileNotFound%%'",
      "mime":"parse_error ILIKE '%%mime%%' OR parse_error ILIKE '%%multipart%%'",
      "charset":"parse_error ILIKE '%%decode%%' OR parse_error ILIKE '%%charset%%'",
      "image":"parse_error ILIKE '%%image%%' OR parse_error ILIKE '%%moira%%'",
    }.get(category)
    if category_sql: where.append(category_sql)
    with connection.cursor() as cur:
        cur.execute("""
          SELECT CASE
            WHEN parse_error ILIKE '%%ascii%%codec%%encode%%' THEN '비정상 URL/문자'
            WHEN parse_error ILIKE '%%does not exist%%' OR parse_error ILIKE '%%FileNotFound%%' THEN '원본 파일 없음'
            WHEN parse_error ILIKE '%%mime%%' OR parse_error ILIKE '%%multipart%%' THEN 'MIME 형식'
            WHEN parse_error ILIKE '%%decode%%' OR parse_error ILIKE '%%charset%%' THEN '문자셋'
            WHEN parse_error ILIKE '%%image%%' OR parse_error ILIKE '%%moira%%' THEN '이미지 수집'
            ELSE '기타' END category, count(*) count
          FROM mail_transfer_manifest WHERE status='parse_failed'
          GROUP BY 1 ORDER BY 2 DESC
        """)
        categories=_dictfetchall(cur)
        cur.execute(f"""
          SELECT id, backup_date, remote_path, local_path, parse_retry_count, parse_error,
                 last_parse_attempt_at, integrity_status
            FROM mail_transfer_manifest WHERE {' AND '.join(where)}
           ORDER BY last_parse_attempt_at DESC NULLS LAST, id DESC LIMIT 500
        """,params)
        rows=_dictfetchall(cur)
    _audit(request,"PARSE_FAILURE_SEARCH",params={"q":q,"category":category})
    return render(request,"mailarchive/parse_failures.html",{"rows":rows,"categories":categories,"q":q,"selected_category":category})


def image_profiler(request):
    if not _admin_required(request):
        return HttpResponse("관리자 권한이 필요합니다.", status=403)
    date_from=request.GET.get("date_from") or ""
    date_to=request.GET.get("date_to") or ""
    filters=[]; params=[]
    if date_from: filters.append("d.created_at >= %s::date"); params.append(date_from)
    if date_to: filters.append("d.created_at < (%s::date + interval '1 day')"); params.append(date_to)
    w=("WHERE "+" AND ".join(filters)) if filters else ""
    with connection.cursor() as cur:
        cur.execute(f"""
          SELECT count(*) total_refs, count(DISTINCT source_url) unique_urls,
                 count(DISTINCT sha256) FILTER(WHERE sha256 IS NOT NULL) unique_hashes,
                 count(*) FILTER(WHERE status='success' AND attempt_count > 0) successful,
                 count(*) FILTER(WHERE status='success' AND attempt_count = 0) cache_hits,
                 count(*) FILTER(WHERE status='failed') failed,
                 count(*) FILTER(WHERE http_status IN (404,410)) expired,
                 coalesce(sum(size_bytes) FILTER(WHERE status='success'),0) bytes,
                 coalesce(sum(extract(epoch from (finished_at-started_at))) FILTER(WHERE finished_at IS NOT NULL),0) elapsed_seconds
          FROM mail_inline_download d {w}
        """,params); summary=_dictfetchall(cur)[0]
        cur.execute(f"""
          SELECT source_url, count(*) refs,
                 count(*) FILTER(WHERE status='success' AND attempt_count > 0) success_count,
                 count(*) FILTER(WHERE status='success' AND attempt_count = 0) cache_hit_count,
                 count(*) FILTER(WHERE status='failed') fail_count,
                 max(size_bytes) size_bytes, max(sha256) sha256,
                 min(created_at) first_seen, max(created_at) last_seen
          FROM mail_inline_download d {w}
          GROUP BY source_url ORDER BY refs DESC LIMIT 100
        """,params); top_urls=_dictfetchall(cur)
        cur.execute(f"""
          SELECT coalesce(http_status,0) http_status, count(*) count
          FROM mail_inline_download d {w} AND status='failed'
          GROUP BY 1 ORDER BY 2 DESC
        """.replace(f"{w} AND", (w+" AND") if w else "WHERE"),params); failures=_dictfetchall(cur)
    summary['cache_hits']=summary.get('cache_hits') or 0
    summary['dedup_rate']=round((summary['cache_hits']*100/(summary.get('total_refs') or 1)),2)
    _audit(request,"IMAGE_PROFILER",params={"date_from":date_from,"date_to":date_to})
    return render(request,"mailarchive/image_profiler.html",{"summary":summary,"top_urls":top_urls,"failures":failures,"date_from":date_from,"date_to":date_to})


def evidence_center(request):
    if not _admin_required(request):
        return HttpResponse("관리자 권한이 필요합니다.", status=403)
    with connection.cursor() as cur:
        cur.execute("""SELECT integrity_status, count(*) count FROM mail_transfer_manifest GROUP BY 1 ORDER BY 2 DESC""")
        statuses=_dictfetchall(cur)
        cur.execute("""SELECT e.id,e.manifest_id,e.event_type,e.result AS event_status,e.expected_sha256,e.sha256 AS actual_sha256,e.details AS detail,e.event_at AS created_at,
                              coalesce(e.local_path,m.local_path) AS local_path,m.remote_path
                         FROM mail_evidence_event e LEFT JOIN mail_transfer_manifest m ON m.id=e.manifest_id
                        ORDER BY e.event_at DESC LIMIT 500""")
        events=_dictfetchall(cur)
    _audit(request,"EVIDENCE_CENTER")
    return render(request,"mailarchive/evidence_center.html",{"statuses":statuses,"events":events})


def system_settings(request):
    if not _admin_required(request):
        return HttpResponse("관리자 권한이 필요합니다.", status=403)
    editable={
      "image.external_policy":"외부 이미지 처리 정책(block/preserve)",
      "image.tracker_policy":"추적 이미지 처리 정책(block/preserve)",
      "evidence.verify_before_parse":"파싱 전 무결성 검증 여부(true/false)",
      "audit.retention_days":"감사 로그 보존 일수",
      "parser.failure_retention_days":"파싱 실패 이력 보존 일수",
    }
    if request.method=="POST":
        for key in editable:
            if key in request.POST:
                value=request.POST.get(key,"").strip()
                with connection.cursor() as cur:
                    cur.execute("""INSERT INTO mail_system_setting(setting_key,setting_value,value_type,description,updated_by,updated_at)
                                   VALUES(%s,%s,'text',%s,%s,now())
                                   ON CONFLICT(setting_key) DO UPDATE SET setting_value=EXCLUDED.setting_value,
                                   description=EXCLUDED.description,updated_by=EXCLUDED.updated_by,updated_at=now()""",
                                [key,value,editable[key],request.user.username])
        _audit(request,"SETTINGS_UPDATE",params={k:request.POST.get(k) for k in editable})
        messages.success(request,"설정을 저장했습니다. 일부 배치 설정은 다음 실행부터 적용됩니다.")
        return redirect("mailarchive:system_settings")
    with connection.cursor() as cur:
        cur.execute("SELECT setting_key,setting_value,description,updated_by,updated_at FROM mail_system_setting ORDER BY setting_key")
        rows={r['setting_key']:r for r in _dictfetchall(cur)}
    items=[{"key":k,"description":d,"value":rows.get(k,{}).get("setting_value","") ,"updated_by":rows.get(k,{}).get("updated_by"),"updated_at":rows.get(k,{}).get("updated_at")} for k,d in editable.items()]
    return render(request,"mailarchive/system_settings.html",{"items":items})
