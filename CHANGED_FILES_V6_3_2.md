# V6.3.2 변경 파일

- `src/mailpull/parser.py`: CID 참조 및 Inline/Attachment 분류
- `src/mailpull/db.py`: Inline 메타데이터 저장, 실제 첨부 개수 계산
- `schema_postgresql.sql`: 첨부 분류 컬럼 추가
- `search_service/mailarchive/models.py`: 계정 및 첨부 분류 모델
- `search_service/mailarchive/views.py`: CID 렌더링, 이미지 전용 메일, 보안 필터, 직원명 표시
- `search_service/mailarchive/urls.py`: Inline 이미지 전용 URL
- `search_service/mailarchive/templates/mailarchive/*.html`: 첨부 분리 및 외부 이미지 버튼
- `search_service/mailarchive/static/mailarchive/*`: 확대 화면 및 UI
- `tests/test_parser.py`: CID/일반 첨부 회귀 테스트
- `upgrade_v6_3_2.bat`, `collectstatic_v6_3_2.bat`: 업그레이드 지원
