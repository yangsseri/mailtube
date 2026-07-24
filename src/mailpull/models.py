from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RemoteFile:
    remote_path: str
    account_id: str
    mailbox_id: str
    date_key: str
    filename: str
    size: int
    mtime: int

    def local_path(self, target_root: Path) -> Path:
        return target_root / "10" / self.account_id / self.mailbox_id / self.date_key / self.filename
