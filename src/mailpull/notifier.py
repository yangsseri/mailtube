from __future__ import annotations

import logging
import smtplib
from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage

LOG = logging.getLogger("mailpull.notifier")


@dataclass(frozen=True)
class RunReport:
    stage: str
    started_at: datetime
    ended_at: datetime
    exit_code: int
    result: str
    details: dict[str, object]

    @property
    def duration_seconds(self) -> int:
        return max(0, int((self.ended_at - self.started_at).total_seconds()))

    def body(self) -> str:
        minutes, seconds = divmod(self.duration_seconds, 60)
        hours, minutes = divmod(minutes, 60)
        lines = [
            f"작업: {self.stage}",
            f"실행시간: {self.started_at:%Y-%m-%d %H:%M:%S}",
            f"종료시간: {self.ended_at:%Y-%m-%d %H:%M:%S}",
            f"소요시간: {hours:02d}:{minutes:02d}:{seconds:02d}",
            f"실행결과: {self.result}",
            f"종료코드: {self.exit_code}",
            "",
            "상세 결과",
        ]
        lines.extend(f"- {key}: {value}" for key, value in self.details.items())
        return "\n".join(lines)


def send_run_report(settings, report: RunReport) -> None:
    if not settings.notify_email_enabled:
        LOG.info("Completion email disabled: stage=%s result=%s", report.stage, report.result)
        return
    if not settings.smtp_host or not settings.notify_email_to:
        LOG.error("Completion email enabled but SMTP_HOST or NOTIFY_EMAIL_TO is missing")
        return

    message = EmailMessage()
    message["Subject"] = f"[메일 아카이브][{report.result}] {report.stage}"
    message["From"] = settings.notify_email_from
    message["To"] = ", ".join(settings.notify_email_to)
    message.set_content(report.body())

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout) as smtp:
            if settings.smtp_starttls:
                smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(message)
        LOG.info("Completion email sent: stage=%s to=%s", report.stage, message["To"])
    except Exception:
        LOG.exception("Completion email send failed: stage=%s", report.stage)
