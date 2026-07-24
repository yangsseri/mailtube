# V6 변경 파일
- src/mailpull/account_sync.py: EDB Redwood DateStyle 대응
- src/mailpull/notifier.py: 단계별 완료 메일
- src/mailpull/config.py: SMTP/OpenSearch 설정
- src/mailpull/puller.py: all/download/parse/index 실행 모드
- run_all.bat, run_download.bat, run_parser.bat, run_index.bat
- register_scheduler_tasks.bat: 02:00/04:30/06:30 등록
- search_service/: 이메일 검색 전용 독립 Django 프로젝트
