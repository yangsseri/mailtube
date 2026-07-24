# Mail Archive V6

## 실행 구조

수동 또는 프롬프트에서 한 번에 실행:

```cmd
run_all.bat
```

실행 순서: Account Sync -> 메일 다운로드 -> EML 파싱 -> 완료 메일.

운영 스케줄:

| 시간 | 배치 | 작업 |
|---|---|---|
| 02:00 | run_download.bat | Account Sync, 메일 다운로드 |
| 04:30 | run_parser.bat | EML 파싱, 메타데이터 저장 |
| 06:30 | run_index.bat | OpenSearch 색인 예약 단계 |

각 단계 종료 시 시작시간, 종료시간, 소요시간, 실행결과와 건수를 SMTP 메일로 발송합니다.
`run_index.bat`는 현재 `OPENSEARCH_ENABLED=false`에서 예약 단계 성공 메일만 발송합니다.

관리자 권한 CMD에서 `register_scheduler_tasks.bat`를 실행하면 세 작업이 등록됩니다.
로그는 `logs/download.log`, `logs/parser.log`, `logs/index.log`로 분리됩니다.

## EDB Advanced Server

Account Sync 원격 연결은 다음 옵션을 사용하여 Redwood DateStyle 오류를 방지합니다.

```python
options="-c datestyle=ISO,YMD -c intervalstyle=postgres"
```

## 오프라인 재설치

```cmd
.venv\Scripts\python.exe -m pip install --no-index --no-build-isolation --find-links wheels .
```

파일 한 개만 긴급 교체할 때는 `src\mailpull`과 `.venv\Lib\site-packages\mailpull` 양쪽에 동일하게 적용할 수 있습니다.
