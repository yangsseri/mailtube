import stat
from types import SimpleNamespace

from mailpull.sftp_client import SecureSftpClient


class Entry:
    def __init__(self, filename, mode, size=0, mtime=0):
        self.filename = filename
        self.st_mode = mode
        self.st_size = size
        self.st_mtime = mtime


def d(name):
    return Entry(name, stat.S_IFDIR | 0o755)


def f(name, size=10, mtime=20):
    return Entry(name, stat.S_IFREG | 0o644, size, mtime)


def settings():
    return SimpleNamespace(
        remote_base_dir="/mdata/10",
        scan_progress_every_accounts=20,
        sftp_operation_retry_count=2,
        sftp_operation_retry_wait_seconds=0,
    )


def test_walk_is_filesystem_driven_and_prunes_other_dates():
    client = SecureSftpClient(settings())
    tree = {
        "/mdata/10": [d("100"), d("inactive-user")],
        "/mdata/10/100": [d("100")],
        "/mdata/10/100/100": [d("20260719"), d("20260720")],
        "/mdata/10/100/100/20260720": [f("a.eml"), d("nested")],
        "/mdata/10/100/100/20260720/nested": [f("b.eml", 11, 21)],
        "/mdata/10/inactive-user": [d("box")],
        "/mdata/10/inactive-user/box": [d("20260720")],
        "/mdata/10/inactive-user/box/20260720": [f("c.eml", 12, 22)],
    }
    visited = []

    def listdir(path):
        visited.append(path)
        return tree.get(path, [])

    client._listdir_attr = listdir
    result = client.snapshot_for_date("20260720")

    assert {x.filename for x in result} == {"a.eml", "b.eml", "c.eml"}
    assert "/mdata/10/100/100/20260719" not in visited
    assert any(x.account_id == "inactive-user" for x in result)


def test_stable_snapshot_alias_only_scans_once():
    client = SecureSftpClient(settings())
    calls = []
    client.snapshot_for_date = lambda date_key: calls.append(date_key) or []
    assert client.stable_snapshot_for_date("20260720") == []
    assert calls == ["20260720"]
