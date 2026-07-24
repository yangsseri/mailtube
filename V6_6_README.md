# MailTube V6.6 - HTML Viewer and Inline Image Fix

## 원인

V6.5C의 HTML 본문은 Django 내부 URL을 iframe으로 열었습니다. Django 설정에는
`XFrameOptionsMiddleware`가 활성화되어 기본 `X-Frame-Options: DENY`가 적용되므로,
브라우저가 같은 MailTube 화면 안에서도 본문 iframe을 거부할 수 있었습니다.
HTML 본문이 없는 메일은 iframe을 열지 않으므로 일부 메일에서만 현상이 나타났습니다.

또한 HTML sanitizer가 호출하는 `_safe_url()` 함수가 누락되어 있었고, iframe sandbox가
same-origin을 허용하지 않아 CID 이미지의 로컬 URL과 인증 세션 사용이 불안정했습니다.

## 수정 내용

1. `body_html` 응답에 `@xframe_options_sameorigin` 적용
2. 본문 iframe sandbox에 `allow-same-origin` 추가
3. 누락된 `_safe_url()` 구현
   - `cid:` 및 `mailpart:`를 Django 로컬 이미지 URL로 변환
   - 안전한 `data:image/*;base64` 허용
   - 폐쇄망 정책에 따라 http/https 외부 URL 차단
   - javascript/vbscript/file/ftp 차단
4. 기본 탭 이름을 `HTML 본문`에서 `내용`으로 변경
5. Moira User-Agent를 `MailTube/6.6`으로 변경
6. 두 제공 EML에 대한 회귀 테스트 추가

## 적용

기존 V6.5C 폴더를 백업한 뒤 이 패키지로 덮어쓰고 웹 서비스를 재시작합니다.
DB 스키마 변경은 없습니다. 기존 메일을 다시 파싱할 필요도 없습니다.

```
run_web.bat
```

이미지 다운로드 상태를 새로 반영해야 하는 메일만 `run_reparse.bat`로 재처리합니다.
