# V6.3.2a 변경 내역

## 로그아웃 405 오류 수정

- 기존 `GET /admin/logout/` 링크를 Django 5 호환 POST 폼으로 변경했습니다.
- `{% csrf_token %}`을 포함해 CSRF 검증을 통과하도록 했습니다.
- 하드코딩 URL 대신 `{% url 'admin:logout' %}`을 사용합니다.
- 기존 상단 메뉴 모양을 유지하도록 로그아웃 버튼 스타일을 추가했습니다.

수정 파일:

- `web/mailarchive/templates/mailarchive/base.html`
- `web/mailarchive/static/mailarchive/css/mailarchive.css`
- `search_service/mailarchive/templates/mailarchive/base.html`
- `search_service/mailarchive/static/mailarchive/css/mailarchive.css`
