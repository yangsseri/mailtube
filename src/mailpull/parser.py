from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from email import policy
from email.header import decode_header, make_header
from email.parser import BytesParser
from email.utils import getaddresses, parsedate_to_datetime
from hashlib import sha256
from pathlib import Path
from typing import Iterable, Protocol
import re

from .moira_images import CollectedImage


@dataclass(frozen=True)
class AttachmentMetadata:
    filename: str | None
    content_type: str
    size_bytes: int
    content_id: str | None
    content_disposition: str | None
    is_inline: bool
    referenced_by_html: bool
    sha256: str
    payload: bytes
    force_store: bool = False
    source_url: str | None = None


@dataclass(frozen=True)
class ParsedMail:
    message_id: str | None
    subject: str | None
    sent_at: datetime | None
    received_at: datetime | None
    mail_from: list[str]
    mail_to: list[str]
    mail_cc: list[str]
    mail_bcc: list[str]
    reply_to: list[str]
    in_reply_to: str | None
    references: list[str]
    thread_key: str | None
    body_text: str | None
    body_html: str | None
    attachments: list[AttachmentMetadata]


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    return value.replace("\x00", "").strip() or None


def _clean_list(values: Iterable[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        cleaned = _clean_text(value)
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            result.append(cleaned)
    return result


def _decode_header(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return _clean_text(str(make_header(decode_header(value))))
    except Exception:
        return _clean_text(value)


def _addresses(values: Iterable[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for _, address in getaddresses(list(values)):
        cleaned = _clean_text(address.lower())
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            result.append(cleaned)
    return result


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
        if dt is None:
            return None
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _received_date(received_headers: list[str]) -> datetime | None:
    for header in received_headers:
        candidate = header.rsplit(";", 1)[-1].strip() if ";" in header else ""
        parsed = _parse_date(candidate)
        if parsed:
            return parsed
    return None


def _payload_bytes(part) -> bytes:
    payload = part.get_payload(decode=True)
    if payload is None:
        raw = part.get_payload()
        if isinstance(raw, str):
            charset = part.get_content_charset() or "utf-8"
            return raw.encode(charset, errors="replace")
        return b""
    return payload


def _part_text(part) -> str | None:
    payload = _payload_bytes(part)
    if not payload:
        return None
    charset = part.get_content_charset() or "utf-8"
    try:
        return _clean_text(payload.decode(charset, errors="replace"))
    except LookupError:
        return _clean_text(payload.decode("utf-8", errors="replace"))


def _thread_key(message_id: str | None, in_reply_to: str | None, references: list[str]) -> str | None:
    root = references[0] if references else (in_reply_to or message_id)
    return sha256(root.encode("utf-8", errors="replace")).hexdigest() if root else None


def _normalize_cid(value: str | None) -> str | None:
    cleaned = _clean_text(value)
    return cleaned.strip("<>").lower() if cleaned else None


def _referenced_cids(html_parts: list[str]) -> set[str]:
    source = "\n".join(html_parts)
    return {m.group(1).strip("<>").lower() for m in re.finditer(r"cid:\s*([^\s\"'<>]+)", source, re.I)}


class HtmlImageCollector(Protocol):
    def rewrite_html(self, html: str) -> tuple[str, list[CollectedImage]]: ...


def parse_eml(path: Path, image_collector: HtmlImageCollector | None = None) -> ParsedMail:
    with path.open("rb") as handle:
        message = BytesParser(policy=policy.default).parse(handle)

    plain_parts: list[str] = []
    html_parts: list[str] = []
    leaf_parts = [p for p in (message.walk() if message.is_multipart() else [message]) if not p.is_multipart()]

    # Read bodies first so Content-ID references can be classified correctly.
    for part in leaf_parts:
        disposition = part.get_content_disposition()
        content_type = (_clean_text(part.get_content_type()) or "application/octet-stream").lower()
        if disposition == "attachment":
            continue
        if content_type == "text/plain":
            text = _part_text(part)
            if text:
                plain_parts.append(text)
        elif content_type == "text/html":
            text = _part_text(part)
            if text:
                html_parts.append(text)

    remote_images: list[CollectedImage] = []
    if image_collector and html_parts:
        rewritten_parts: list[str] = []
        for html_part in html_parts:
            rewritten, images = image_collector.rewrite_html(html_part)
            rewritten_parts.append(rewritten)
            remote_images.extend(images)
        html_parts = rewritten_parts

    referenced_cids = _referenced_cids(html_parts)
    attachments: list[AttachmentMetadata] = []
    for part in leaf_parts:
        disposition = part.get_content_disposition()
        filename = _decode_header(part.get_filename())
        content_type = (_clean_text(part.get_content_type()) or "application/octet-stream").lower()
        content_id = _normalize_cid(part.get("Content-ID"))
        payload = _payload_bytes(part)
        referenced = bool(content_id and content_id in referenced_cids)
        is_binary_part = content_type not in {"text/plain", "text/html"}
        should_store = disposition == "attachment" or bool(filename) or bool(content_id) or is_binary_part
        if not should_store:
            continue
        is_inline = referenced or disposition == "inline" or (content_type.startswith("image/") and bool(content_id))
        attachments.append(AttachmentMetadata(
            filename=filename,
            content_type=content_type,
            size_bytes=len(payload),
            content_id=content_id,
            content_disposition=disposition,
            is_inline=is_inline,
            referenced_by_html=referenced,
            sha256=sha256(payload).hexdigest(),
            payload=payload,
        ))

    existing_cids = {item.content_id for item in attachments if item.content_id}
    for image in remote_images:
        if image.content_id in existing_cids:
            continue
        attachments.append(AttachmentMetadata(
            filename=image.filename,
            content_type=image.content_type,
            size_bytes=len(image.payload),
            content_id=image.content_id,
            content_disposition="inline",
            is_inline=True,
            referenced_by_html=True,
            sha256=sha256(image.payload).hexdigest(),
            payload=image.payload,
            force_store=True,
            source_url=image.source_url,
        ))
        existing_cids.add(image.content_id)

    message_id = _clean_text(message.get("Message-ID"))
    in_reply_to = _clean_text(message.get("In-Reply-To"))
    references = _clean_list((message.get("References") or "").split())
    return ParsedMail(
        message_id=message_id,
        subject=_decode_header(message.get("Subject")),
        sent_at=_parse_date(message.get("Date")),
        received_at=_received_date(message.get_all("Received", [])),
        mail_from=_addresses(message.get_all("From", [])),
        mail_to=_addresses(message.get_all("To", [])),
        mail_cc=_addresses(message.get_all("Cc", [])),
        mail_bcc=_addresses(message.get_all("Bcc", [])),
        reply_to=_addresses(message.get_all("Reply-To", [])),
        in_reply_to=in_reply_to,
        references=references,
        thread_key=_thread_key(message_id, in_reply_to, references),
        body_text=_clean_text("\n\n".join(plain_parts)),
        body_html=_clean_text("\n\n".join(html_parts)),
        attachments=attachments,
    )
