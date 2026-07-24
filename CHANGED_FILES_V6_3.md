# Changed Files - V6.3

## Modified

- `search_service/mailarchive/views.py`
  - HTML 본문 우선 표시
  - 원본 EML 본문 fallback 파싱
  - HTML sanitizer와 CSP 적용
  - CID 이미지 data URL 변환
  - HTML 본문, MIME 원문, 첨부 미리보기 endpoint 추가
  - 제목/본문 검색 링크의 검색어 하이라이트 지원
  - 본문 검색 시 `body_text`와 `body_html` 모두 조회
- `search_service/mailarchive/urls.py`
  - body-html, mime, attachment preview URL 추가
- `search_service/mailarchive/templates/mailarchive/detail.html`
  - HTML/Text/Header/MIME 탭
  - Outlook형 메일 상세 화면
  - 인쇄, 원본 EML, 미리보기 및 다운로드 기능
- `search_service/mailarchive/templates/mailarchive/search.html`
  - 상세 페이지에 검색 키워드 전달
- `search_service/mailarchive/static/mailarchive/css/mailarchive.css`
  - 상세 탭, iframe, 첨부 버튼, 인쇄 CSS 추가
- `search_service/mailarchive/static/mailarchive/js/mailarchive.js`
  - 상세 탭 전환 추가
- `search_service/staticfiles/`
  - V6.3 정적 파일 재수집 및 WhiteNoise manifest 갱신
- `pyproject.toml`
  - version 0.6.3

## Added

- `V6_3_README.md`
- `CHANGED_FILES_V6_3.md`

## Database

DB 스키마 변경 없음.
