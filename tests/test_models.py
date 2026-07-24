from pathlib import Path

from mailpull.models import RemoteFile


def test_local_path_preserves_server_layout():
    item = RemoteFile(
        remote_path="/mdata/10/123/123/20260712/a.eml",
        account_id="123",
        mailbox_id="123",
        date_key="20260712",
        filename="a.eml",
        size=10,
        mtime=1,
    )
    assert item.local_path(Path("/tmp/target")) == Path("/tmp/target/10/123/123/20260712/a.eml")
