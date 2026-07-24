from mailpull.db import ManifestRepository
from mailpull.models import RemoteFile


def test_identity_is_stable():
    item = RemoteFile(
        remote_path="/mdata/10/715/715/20260714/a.eml",
        account_id="715",
        mailbox_id="715",
        date_key="20260714",
        filename="a.eml",
        size=123,
        mtime=456,
    )
    assert ManifestRepository.identity("mail01", item) == (
        "mail01", item.remote_path, 123, 456
    )
