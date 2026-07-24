from mailpull.db import _account_id_from_path, _domain


def test_account_id_from_remote_path():
    assert _account_id_from_path('/mdata/10/37/37/20260715/a.eml') == '37'


def test_domain():
    assert _domain('A@KSNET.CO.KR') == 'ksnet.co.kr'
