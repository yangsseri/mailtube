# V6.3.1 변경 파일

- `src/mailpull/db.py`: 계정 이력 보조 매핑, 도메인 정규화, 날짜 fallback
- `search_service/mailarchive/models.py`: `display_mail_at` 속성
- `search_service/mailarchive/templates/mailarchive/search.html`: 날짜 fallback 표시
- `search_service/mailarchive/templates/mailarchive/detail.html`: 날짜 fallback 표시
- `run_reparse.bat`: 날짜별 강제 재파싱
- `V6_3_1_README.md`: 적용 및 검증 절차
- `tests/test_v631_helpers.py`: 경로/도메인/날짜 보완 테스트
