from __future__ import annotations

from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from .audit import write_audit


@receiver(user_logged_in)
def audit_login_success(sender, request, user, **kwargs):
    if request is not None:
        write_audit(request, "login_success", username=user.get_username())


@receiver(user_logged_out)
def audit_logout(sender, request, user, **kwargs):
    if request is not None:
        username = user.get_username() if user is not None else "anonymous"
        write_audit(request, "logout", username=username)


@receiver(user_login_failed)
def audit_login_failed(sender, credentials, request, **kwargs):
    if request is not None:
        username = str((credentials or {}).get("username") or "unknown")
        write_audit(request, "login_failed", username=username, result="FAILURE")
