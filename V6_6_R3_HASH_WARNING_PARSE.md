# MailTube V6.6 R3

## 변경 사항
- EML SHA-256 불일치 시 파싱을 중단하지 않고 WARNING 기록 후 계속 파싱합니다.
- 최초 수집 해시(`sha256`)는 덮어쓰지 않습니다.
- 현재 파일 해시(`current_sha256`)와 파싱에 사용한 해시(`parsed_sha256`)를 별도 보관합니다.
- 최초 불일치 시각(`integrity_mismatch_at`)을 기록합니다.
- 감사 테이블에는 `HASH_MISMATCH`, result=`warning`, parse_allowed=true로 남깁니다.
- 파일 누락/읽기 실패/EML 해석 실패는 기존처럼 파싱 실패 처리합니다.

## 적용
1. 기존 폴더 백업
2. 이 패키지를 기존 설치 폴더에 덮어쓰기
3. `apply_v6_6_r3_update.bat` 실행
4. 배치 및 Django 재시작
