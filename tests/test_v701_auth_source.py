from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_v701_login_urls_and_settings():
    urls = (ROOT / "search_service/mailsearch_service/urls.py").read_text(encoding="utf-8")
    settings = (ROOT / "search_service/mailsearch_service/settings.py").read_text(encoding="utf-8")
    base = (ROOT / "search_service/mailarchive/templates/mailarchive/base.html").read_text(encoding="utf-8")
    login = (ROOT / "search_service/mailarchive/templates/mailarchive/login.html").read_text(encoding="utf-8")
    assert 'path("login/"' in urls
    assert 'path("logout/"' in urls
    assert 'LOGIN_URL = "/login/"' in settings
    assert "{% url 'logout' %}" in base
    assert "MailTube" in login
    assert "로그아웃되었습니다." in login


def test_user_views_use_login_required():
    source = (ROOT / "search_service/mailarchive/views.py").read_text(encoding="utf-8")
    for name in ("search", "detail", "body_html", "inline_image", "mime_source", "download_eml", "download_attachment", "preview_attachment"):
        marker = f"def {name}("
        pos = source.index(marker)
        assert "@login_required" in source[max(0, pos - 100):pos]
