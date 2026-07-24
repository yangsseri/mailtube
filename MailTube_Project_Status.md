# MailTube 프로젝트 요약서

작성 기준 버전: **V6.5C**  
작성일: **2026-07-22**

## 1. 프로젝트 목적

MailTube는 사내 메일 백업 파일을 수집하고, EML을 분석해 PostgreSQL에 메타데이터를 저장한 뒤 Django 웹 화면에서 검색·조회하기 위한 오프라인 아카이빙 시스템이다.

주요 목적은 다음과 같다.

- SFTP 기반 메일 백업 파일 수집
- EML 헤더·본문·첨부파일 파싱
- 송신·수신·자동포워딩 추정 분류
- 원격 HTML 인라인 이미지의 로컬 수집
- PostgreSQL 기반 검색 및 감사 이력 관리
- Django 웹 화면에서 메일 조회

## 2. 현재 구성

- 실행 환경: Windows 11 / Python 3.11 가상환경
- 수집: SFTP
- 파서: Python `email` 패키지 기반
- 데이터베이스: PostgreSQL
- 웹: Django
- 원격 이미지 원본: Moira 웹메일
- 배치 실행: `run_*.bat`

주요 소스 경로:

```text
src/mailpull/
  puller.py          전체 실행 및 파싱 작업 제어
  parser.py          EML 분석
  moira_images.py    Moira 로그인 및 인라인 이미지 수집
  db.py              PostgreSQL 저장
  config.py          .env 설정 로딩
```

## 3. 처리 흐름

```text
SFTP 메일 백업
    ↓
로컬 EML 저장
    ↓
EML 파싱
    ├─ From / To / Cc / Bcc / 날짜 / 제목
    ├─ 본문 text / html
    ├─ 첨부파일
    └─ Moira 원격 인라인 이미지
          ↓
      로컬 이미지 저장 및 HTML cid 치환
    ↓
PostgreSQL 저장
    ↓
Django 검색·조회
```

## 4. 주요 설계 결정

### 4.1 수집 메일함과 실제 발신·수신 주소 분리

수집 대상 계정은 원본 메일의 From, To, Cc와 별도로 관리한다. 이를 통해 자동 포워딩이나 공용계정 수집에서도 원본 송수신 관계를 유지한다.

### 4.2 방향 분류

현재 방향 값은 다음과 같다.

- 수신
- 송신
- 자동포워딩(추정)

### 4.3 인라인 이미지 처리

HTML에 Moira 원격 이미지 URL이 있으면 다음 순서로 처리한다.

1. Moira 로그인
2. 인증 쿠키 유지
3. 이미지 GET 요청
4. 이미지 바이트와 메타정보 저장
5. HTML의 원격 URL을 `cid:`로 치환
6. 웹 조회 시 로컬 이미지 사용

이미지 다운로드가 실패해도 전체 EML 파싱은 중단하지 않는다. 원본 URL은 HTML에 유지하고 실패 내역을 DB에 기록한다.

## 5. Moira 인증 방식

확인된 실제 인증 요청:

```http
POST https://moira.ksnet.co.kr/api/login
Content-Type: application/json
X-Requested-With: XMLHttpRequest
```

요청 본문:

```json
{
  "username": "계정",
  "password": "비밀번호",
  "captcha": "",
  "returnUrl": ""
}
```

성공 응답 조건:

- HTTP 200
- 응답 JSON `code = "200"`
- 응답 JSON `message = "OK"`
- `GOSSOcookie` 발급

이미지 요청은 로그인 후 같은 CookieJar의 `GOSSOcookie`를 사용한다.

권장 `.env`:

```env
MOIRA_IMAGE_ENABLED=true
MOIRA_BASE_URL=https://moira.ksnet.co.kr
MOIRA_AUTH_TYPE=json
MOIRA_LOGIN_PATH=/api/login
MOIRA_USERNAME_FIELD=username
MOIRA_PASSWORD_FIELD=password
MOIRA_LOGIN_EXTRA_FORM=captcha=&returnUrl=
```

## 6. DB 관련 주요 항목

인라인 이미지 기능에서 사용하는 주요 항목:

- 메일 메타데이터의 `image_status`
- `mail_inline_download`
- `mail_inline_image`

`mail_inline_download`에는 다음 정보가 기록된다.

- 원본 URL
- 성공·실패 상태
- 시도 횟수
- HTTP 상태
- Content-Type
- 파일 크기
- SHA-256
- 오류 메시지
- 시작·종료 시각

## 7. 버전 변경 이력 요약

### V6.5A

- 원격 인라인 이미지 수집 기능 추가
- 이미지 다운로드 및 cid 치환 구조 추가
- 이미지 관련 DB 테이블과 상태값 추가

### V6.5A DB Fixed

- 별도 DB_DSN 의존 대신 기존 DB_HOST, DB_NAME, DB_USER, DB_PASSWORD 설정을 재사용하도록 업그레이드 스크립트 수정

### V6.5B

- Moira 로그인 방식을 기존 form 방식에서 JSON API 방식으로 변경
- `/api/login` 적용
- `GOSSOcookie` 확인
- 이미지 실패 시 전체 EML 파싱 계속
- JSON 로그인 테스트 추가

### V6.5C

- Parser와 Moira 처리 상태를 콘솔과 파일에 상세 기록
- 실행 시작·종료 로그 추가
- 파싱 후보 총건수 표시
- 파일별 START / OK / FAIL 로그 추가
- 50건 단위 진행률, 속도, 예상 잔여시간 표시
- Moira 로그인 시작·성공·실패 로그 추가
- 이미지 다운로드 시작·성공·실패·캐시 로그 추가
- 로그 파일 20MB 단위 회전, 최대 10개 백업
- `run_reparse.bat` 실행 시 콘솔에서도 실시간 로그 표시

## 8. V6.5C 로그 예시

```text
2026-07-22 16:30:00 INFO mailpull [RUN] START version=6.5C mode=parse date=20260721 reparse=True
2026-07-22 16:30:00 INFO mailpull [PARSER] Candidate scan complete date=20260721 total=1250
2026-07-22 16:30:00 INFO mailpull [PARSER] START file=1/1250 manifest_id=1001 path=...
2026-07-22 16:30:00 INFO mailpull [MOIRA] LOGIN START method=POST url=https://moira.ksnet.co.kr/api/login auth_type=json
2026-07-22 16:30:01 INFO mailpull [MOIRA] LOGIN OK http_status=200 response_code=200 cookie=GOSSOcookie
2026-07-22 16:30:01 INFO mailpull [MOIRA] IMAGE START url=https://moira.ksnet.co.kr/resources/images/mail/inline/...
2026-07-22 16:30:01 INFO mailpull [MOIRA] IMAGE OK http_status=200 content_type=image/png bytes=24518 attempt=1 url=...
2026-07-22 16:30:01 INFO mailpull [PARSER] OK file=1/1250 manifest_id=1001 elapsed=1.12s attachments=2 remote_images_ok=1 remote_images_failed=0
2026-07-22 16:31:10 INFO mailpull [PARSER] PROGRESS processed=50/1250 success=49 failed=1 rate=0.71 files/sec eta=1690s
```

로그 위치:

```text
logs\reparse_YYYYMMDD.log
```

로그 파일은 20MB를 넘으면 자동 회전한다.

```text
reparse_20260721.log
reparse_20260721.log.1
reparse_20260721.log.2
...
```

## 9. 실행 방법

재파싱:

```bat
run_reparse.bat 20260721
```

실행 중 로그는 콘솔에 실시간 표시되고 동시에 다음 파일에 저장된다.

```text
logs\reparse_20260721.log
```

## 10. 중단 후 재실행 문제

강제 중단 시 `.lock_parser` 폴더가 남을 수 있다.

먼저 실제 MailTube Python 프로세스가 실행 중인지 확인한다.

```bat
tasklist | findstr /I python
```

실행 중인 Parser가 없다면 잠금 폴더를 삭제한다.

```bat
rmdir /s /q .lock_parser
```

그 후 재실행한다.

```bat
run_reparse.bat 20260721
```

PostgreSQL advisory lock도 사용하므로 비정상 종료 시 DB 연결이 종료되면 서버 측 작업 잠금은 자동 해제된다.

## 11. 운영 확인 방법

정상 여부는 다음 세 곳에서 확인한다.

1. 콘솔 실시간 로그
2. `logs\reparse_YYYYMMDD.log`
3. PostgreSQL 이미지 다운로드 이력

확인 SQL 예시:

```sql
SELECT status, http_status, content_type, size_bytes,
       source_url, error_message, started_at, finished_at
FROM mail_inline_download
ORDER BY id DESC
LIMIT 50;
```

이미지 상태 집계:

```sql
SELECT image_status, COUNT(*)
FROM mail_message_metadata
GROUP BY image_status
ORDER BY image_status;
```

## 12. 보안 유의사항

- `.env` 파일을 외부에 공유하지 않는다.
- 로그에 비밀번호와 쿠키 값은 기록하지 않는다.
- 로그에는 메일 파일 경로, 이미지 URL, 계정 문자열이 포함될 수 있으므로 접근 권한을 제한한다.
- 운영 서버에서 `MOIRA_VERIFY_SSL=false` 사용은 가능한 피한다.

## 13. 향후 개선 후보

- Ctrl+C 중단 시 `.lock_parser` 자동 정리 강화
- 웹 관리 화면에서 파서 진행률 조회
- 실패 이미지 재시도 전용 기능
- 파싱 작업 상태 대시보드
- 일자별 성공·실패 통계
- 오래된 로그 자동 정리 정책
- 이미지 다운로드 병렬화 검토
