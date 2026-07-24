# MailTube V6.6 R3a

## 수정 내용

- `apply_v6_6_r3_update.bat`의 잘못된 `initialize_schema()` 호출을 수정했습니다.
- 실제 Repository API인 `initialize()`를 사용합니다.
- `ManifestRepository` 생성 시 `.env`의 DB DSN 및 기존 설정값을 올바르게 전달합니다.
- 패키지 버전을 `0.6.6.post3`으로 올려 설치 여부를 구분할 수 있게 했습니다.
- 해시 불일치 시 감사 이력을 기록하고 현재 파일 기준으로 파싱을 계속하는 R3 정책은 그대로 유지됩니다.

## 적용

1. 기존 MailTube 폴더를 백업합니다.
2. 압축 내용을 기존 설치 폴더에 덮어씁니다.
3. `apply_v6_6_r3_update.bat`를 실행합니다.
4. 완료 후 Parser와 Django 서비스를 재시작합니다.

정상 설치 로그에는 다음이 표시됩니다.

```text
Successfully installed mail-archive-pull-0.6.6.post3
V6.6 R3a schema update complete
MailTube V6.6 R3a update completed.
```
