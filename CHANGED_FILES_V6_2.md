# Changed Files - V6.2

- `search_service/mailarchive/views.py`
  - 통합 직원 검색
  - 검색 대상 선택 방식
  - 페이지당 표시 건수 선택
  - 검색조건 보존 페이징
- `search_service/mailarchive/templates/mailarchive/base.html`
  - 공통 레이아웃 추가
- `search_service/mailarchive/templates/mailarchive/search.html`
  - 2줄 검색 조건, 접기/펼치기, 결과 테이블, 페이징 UI
- `search_service/mailarchive/templates/mailarchive/detail.html`
  - 메일 상세 화면 개편
- `search_service/mailarchive/static/mailarchive/css/mailarchive.css`
  - 완전 오프라인 전용 UI 스타일
- `search_service/mailarchive/static/mailarchive/js/mailarchive.js`
  - 검색 조건 접기/펼치기와 검색 중 버튼 처리
