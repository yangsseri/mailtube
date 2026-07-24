# V6.3.2b 변경사항

## 다운로드 중복 실행 방지

- 로컬 `.lock_download` 디렉터리 방식을 제거했습니다.
- PostgreSQL 세션 Advisory Lock(`mailpull.download`)을 사용합니다.
- 동일 PC뿐 아니라 다른 PC/서버에서 같은 DB를 대상으로 실행한 경우도 중복 실행을 차단합니다.
- 두 번째 실행은 Account Sync와 SFTP 접속 전에 종료코드 `10`으로 종료합니다.
- 실행 프로세스가 비정상 종료되면 PostgreSQL 연결 종료와 함께 잠금이 자동 해제됩니다.
- `download.log`에 잠금 확인, 획득, 중복 건너뜀, 해제 시점을 기록합니다.

## 예상 로그

정상 실행:

```text
INFO Checking PostgreSQL advisory lock job=mailpull.download
INFO PostgreSQL advisory lock acquired job=mailpull.download
...
INFO PostgreSQL advisory lock releasing job=mailpull.download
```

중복 실행:

```text
INFO Checking PostgreSQL advisory lock job=mailpull.download
WARNING Download skipped: PostgreSQL advisory lock is already held job=mailpull.download
```

`.env`에 별도 잠금 설정은 필요하지 않습니다. 기존 `DB_DSN`의 PostgreSQL 계정을 그대로 사용합니다.
