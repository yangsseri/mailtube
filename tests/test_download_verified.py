import hashlib
from pathlib import Path
from types import SimpleNamespace

from mailpull.models import RemoteFile
from mailpull.sftp_client import SecureSftpClient


class FakeRemoteFile:
    def __init__(self, data: bytes):
        self.data = data
        self.offset = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self, size: int):
        if self.offset >= len(self.data):
            return b""
        chunk = self.data[self.offset:self.offset + size]
        self.offset += len(chunk)
        return chunk


class FakeSftp:
    def __init__(self, data: bytes, mtime: int):
        self.data = data
        self.mtime = mtime

    def open(self, path, mode):
        return FakeRemoteFile(self.data)

    def stat(self, path):
        return SimpleNamespace(st_size=len(self.data), st_mtime=self.mtime)


def test_download_verified_uses_part_then_atomic_rename(tmp_path):
    data = b"example eml content"
    item = RemoteFile(
        remote_path="/mdata/10/1/1/20260712/mail.eml",
        account_id="1", mailbox_id="1", date_key="20260712",
        filename="mail.eml", size=len(data), mtime=100,
    )
    client = object.__new__(SecureSftpClient)
    client.sftp = FakeSftp(data, 100)

    final_path, digest = client.download_verified(item, tmp_path)

    assert final_path.read_bytes() == data
    assert digest == hashlib.sha256(data).hexdigest()
    assert not Path(str(final_path) + ".part").exists()
