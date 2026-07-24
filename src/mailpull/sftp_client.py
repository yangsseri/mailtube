from __future__ import annotations

import hashlib
import logging
import os
import posixpath
import socket
import stat
import time
from pathlib import Path
from typing import Callable

import paramiko

from .config import Settings
from .models import RemoteFile

LOG = logging.getLogger("mailpull")


class SecureSftpClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.ssh: paramiko.SSHClient | None = None
        self.sftp: paramiko.SFTPClient | None = None

    def __enter__(self) -> "SecureSftpClient":
        ssh = paramiko.SSHClient()
        ssh.load_system_host_keys()

        if self.settings.sftp_host_key_policy == "reject":
            ssh.set_missing_host_key_policy(paramiko.RejectPolicy())
        else:
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        ssh.connect(
            hostname=self.settings.sftp_host,
            port=self.settings.sftp_port,
            username=self.settings.sftp_user,
            password=self.settings.sftp_password,
            look_for_keys=False,
            allow_agent=False,
            timeout=self.settings.sftp_connect_timeout,
            banner_timeout=self.settings.sftp_connect_timeout,
            auth_timeout=self.settings.sftp_connect_timeout,
        )

        transport = ssh.get_transport()
        if transport:
            transport.set_keepalive(30)

        self.ssh = ssh
        self.sftp = ssh.open_sftp()
        # Paramiko's SFTP operations use this channel timeout after connection.
        self.sftp.get_channel().settimeout(self.settings.sftp_operation_timeout)
        LOG.info(
            "SFTP operation timeout configured timeout=%ss retries=%s",
            self.settings.sftp_operation_timeout,
            self.settings.sftp_operation_retry_count,
        )
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.sftp:
            self.sftp.close()
        if self.ssh:
            self.ssh.close()

    def _with_retry(self, operation: str, remote_path: str, func: Callable[[], object]):
        attempts = self.settings.sftp_operation_retry_count
        for attempt in range(1, attempts + 1):
            try:
                return func()
            except (socket.timeout, TimeoutError, EOFError, OSError, paramiko.SSHException) as exc:
                if attempt >= attempts:
                    LOG.error(
                        "SFTP operation failed operation=%s path=%s attempt=%s/%s error=%s",
                        operation,
                        remote_path,
                        attempt,
                        attempts,
                        exc,
                    )
                    raise
                LOG.warning(
                    "SFTP operation retry operation=%s path=%s attempt=%s/%s error=%s",
                    operation,
                    remote_path,
                    attempt,
                    attempts,
                    exc,
                )
                time.sleep(self.settings.sftp_operation_retry_wait_seconds)
        raise RuntimeError("unreachable")

    def _listdir_attr(self, remote_dir: str):
        assert self.sftp is not None
        return self._with_retry("listdir", remote_dir, lambda: self.sftp.listdir_attr(remote_dir))

    def _stat(self, remote_path: str):
        assert self.sftp is not None
        return self._with_retry("stat", remote_path, lambda: self.sftp.stat(remote_path))

    def _list_account_dirs(self) -> list[str]:
        result: list[str] = []
        for entry in self._listdir_attr(self.settings.remote_base_dir):
            if stat.S_ISDIR(entry.st_mode):
                result.append(entry.filename)
        return sorted(result)

    def _walk_account_for_date(self, account_name: str, date_key: str) -> list[RemoteFile]:
        """Recursively scan one top-level account directory for the target date.

        The scan is filesystem-driven and does not consult account active/inactive
        state. Other YYYYMMDD directories are pruned so a daily run does not walk
        the complete historical archive.
        """
        account_root = posixpath.join(self.settings.remote_base_dir, account_name)
        stack = [(account_root, False)]
        found: list[RemoteFile] = []

        while stack:
            current, inside_target_date = stack.pop()
            entries = self._listdir_attr(current)

            for entry in entries:
                child = posixpath.join(current, entry.filename)
                if stat.S_ISDIR(entry.st_mode):
                    # Do not traverse date partitions other than the requested day.
                    if entry.filename.isdigit() and len(entry.filename) == 8 and entry.filename != date_key:
                        continue
                    stack.append((child, inside_target_date or entry.filename == date_key))
                    continue

                if not stat.S_ISREG(entry.st_mode) or not inside_target_date:
                    continue

                relative = posixpath.relpath(child, self.settings.remote_base_dir)
                parts = [part for part in relative.split("/") if part]
                mailbox_id = parts[-3] if len(parts) >= 3 else account_name
                found.append(
                    RemoteFile(
                        remote_path=child,
                        account_id=account_name,
                        mailbox_id=mailbox_id,
                        date_key=date_key,
                        filename=entry.filename,
                        size=int(entry.st_size),
                        mtime=int(entry.st_mtime),
                    )
                )
        return found

    def snapshot_for_date(self, date_key: str) -> list[RemoteFile]:
        """Build a one-pass filesystem snapshot for the requested date."""
        started = time.monotonic()
        files: list[RemoteFile] = []
        account_dirs = self._list_account_dirs()
        total = len(account_dirs)
        failed_accounts = 0
        LOG.info(
            "SFTP scan started root=%s date=%s account_dirs=%s mode=one_pass_walk",
            self.settings.remote_base_dir,
            date_key,
            total,
        )

        for index, account_name in enumerate(account_dirs, 1):
            try:
                files.extend(self._walk_account_for_date(account_name, date_key))
            except Exception as exc:
                failed_accounts += 1
                LOG.exception("SFTP account scan failed account=%s error=%s", account_name, exc)

            progress_every = self.settings.scan_progress_every_accounts
            if index % progress_every == 0 or index == total:
                LOG.info(
                    "SFTP scan progress accounts=%s/%s files=%s failed_accounts=%s elapsed=%.1fs current=%s",
                    index,
                    total,
                    len(files),
                    failed_accounts,
                    time.monotonic() - started,
                    account_name,
                )

        LOG.info(
            "SFTP scan complete accounts=%s files=%s failed_accounts=%s elapsed=%.1fs",
            total,
            len(files),
            failed_accounts,
            time.monotonic() - started,
        )
        return files

    def stable_snapshot_for_date(self, date_key: str) -> list[RemoteFile]:
        """Backward-compatible alias; V6.3.3 intentionally performs one scan only."""
        return self.snapshot_for_date(date_key)

    def download_verified(self, item: RemoteFile, target_root: Path) -> tuple[Path, str]:
        assert self.sftp is not None

        final_path = item.local_path(target_root)
        final_path.parent.mkdir(parents=True, exist_ok=True)
        part_path = final_path.with_name(final_path.name + ".part")

        if part_path.exists():
            part_path.unlink()

        hasher = hashlib.sha256()
        try:
            self._stat(item.remote_path)

            remote_file = self._with_retry("open", item.remote_path, lambda: self.sftp.open(item.remote_path, "rb"))
            with remote_file, open(part_path, "wb") as local_file:
                while True:
                    chunk = remote_file.read(1024 * 1024)
                    if not chunk:
                        break
                    local_file.write(chunk)
                    hasher.update(chunk)

                local_file.flush()
                os.fsync(local_file.fileno())

            remote_after = self._stat(item.remote_path)
            local_size = part_path.stat().st_size

            if local_size != item.size:
                raise IOError(f"Size mismatch: expected={item.size}, local={local_size}")

            if int(remote_after.st_size) != item.size or int(remote_after.st_mtime) != item.mtime:
                raise IOError("Remote file changed during transfer")

            os.replace(part_path, final_path)
            return final_path, hasher.hexdigest()

        except FileNotFoundError:
            if part_path.exists():
                part_path.unlink()
            raise
        except Exception:
            if part_path.exists():
                part_path.unlink()
            raise
