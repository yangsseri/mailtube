# Mail Archive V6.3.1

V6.3.1은 V6.3의 HTML 중심 상세 화면을 유지하면서 기존 데이터의 `미분류`, 직원 공란, 날짜 공란, 사내/외부 오분류를 재파싱으로 복구하도록 보완한 버전입니다.

## 주요 변경

- 원격 경로 `/mdata/10/{mail_user_seq}/{mail_user_seq}/...`에서 계정번호를 추출해 `mail_account_master`와 매핑
- 메일 시점에 맞는 계정 이력을 우선 조회하고, 이력 조건이 맞지 않으면 동일 `mail_user_seq`의 최신 계정으로 안전하게 보조 매핑
- 메일함 주소가 From과 같으면 `sent`, To/Cc/Bcc에 있으면 `received`
- `COMPANY_DOMAINS` 값을 공백, 선행 `@`, 끝 마침표와 무관하게 정규화하여 사내/외부 판정
- `effective_mail_at`이 비어 있는 구버전 데이터는 화면에서 `received_at`, `sent_at` 순으로 날짜 표시
- 새 파싱 데이터는 헤더 날짜가 없을 때 원격 파일 수정시각, 다운로드 시각, 백업일 순으로 날짜 보완
- 특정 날짜를 기존 `parsed` 상태까지 다시 처리하는 `run_reparse.bat` 추가

## V6.3에서 업그레이드

1. 실행 중인 parser와 웹 서비스를 중지합니다.
2. V6.3.1의 `src`, `search_service`, 배치 파일을 기존 설치 폴더에 덮어씁니다.
3. 기존 `.env`와 데이터 폴더는 유지합니다.
4. 정적 파일을 다시 수집합니다.

```cmd
.venv\Scripts\python.exe search_service\manage.py collectstatic --noinput
```

5. 웹 서비스를 재시작합니다.

```cmd
run_web_console.bat
```

## 2026-07-19 데이터 재파싱

Account Sync가 완료된 상태에서 실행합니다.

```cmd
run_reparse.bat 20260719
```

로그:

```text
logs\reparse_20260719.log
```

재파싱은 원본 EML을 다시 읽고 같은 `manifest_id` 행을 UPDATE하므로 메일 메타데이터 행을 중복 생성하지 않습니다.

## 확인 SQL

```sql
select
    m.id,
    m.mailbox_account_id,
    m.mailbox_address,
    m.employee_number,
    m.employee_name,
    m.mail_direction,
    m.is_internal,
    m.effective_mail_at,
    t.remote_path
from mail_message_metadata m
join mail_transfer_manifest t on t.id = m.manifest_id
where m.subject = '[블록체인사업팀] 주간 업무 보고 자료 공유의 건'
order by t.remote_path;
```

`/mdata/10/701/701/...` 행은 김성현/송신, `/mdata/10/129/129/...` 행은 김상진/수신으로 표시되는 것이 정상입니다.
