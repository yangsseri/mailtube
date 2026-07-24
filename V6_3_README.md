# Mail Archive V6.3

V6.3은 V6.2 검색 UI를 유지하면서 메일 상세 화면을 HTML 본문 중심으로 개편한 버전입니다.

## 본문 표시 우선순위

1. `mail_message_metadata.body_html`
2. DB HTML이 비어 있으면 원본 EML의 `text/html`
3. HTML이 없으면 `body_text` 또는 EML의 `text/plain`

HTML 본문은 별도의 sandbox iframe으로 표시합니다. 메일 서식, 표, 박스, 글꼴, 인라인 스타일과 CID 이미지는 가능한 범위에서 유지합니다.

보안을 위해 다음 항목은 차단합니다.

- script, iframe, form, object, embed
- JavaScript 이벤트 속성
- 외부 추적 이미지와 외부 CSS
- 위험한 CSS expression, javascript URL

외부 링크는 새 창으로 열 수 있지만 iframe과 본문 페이지에는 엄격한 Content-Security-Policy가 적용됩니다.

## 상세 화면 기능

- HTML 본문 기본 탭
- 텍스트 본문 탭
- 전체 메일 헤더 탭
- MIME 원문 탭 및 새 창 보기
- 원본 EML 다운로드
- 인쇄
- 검색어 HTML 본문 하이라이트
- PDF, 이미지, 텍스트 첨부파일 미리보기
- 모든 첨부파일 다운로드
- DB 본문이 비어 있을 때 원본 EML 재파싱

## 기존 V6.2에서 업그레이드

프로그램을 중지하고 V6.3 파일을 덮어쓴 후 다음 명령을 실행합니다.

```cmd
.venv\Scripts\python.exe search_service\manage.py collectstatic --noinput
```

이후 웹 서비스를 재시작합니다.

```cmd
run_web_console.bat
```

또는 기존 작업 스케줄러/서비스로 등록된 웹 프로세스를 재시작합니다.

DB 스키마 변경은 없습니다. 기존 `.env`를 그대로 사용할 수 있습니다.

## 신규 설치

```cmd
install_offline.bat
install_web_offline.bat
initialize_web.bat
run_web_console.bat
```

모든 Python 라이브러리 wheel은 `wheels` 폴더에 포함되어 있어 인터넷 연결 없이 설치할 수 있습니다.

## 주의사항

- 아직 파싱하지 않은 날짜의 메일은 DB 본문이 비어 있을 수 있습니다. 원본 EML 경로가 존재하면 상세 화면에서 임시 재파싱하여 표시하지만, 본문 검색을 위해서는 해당 날짜를 parser로 처리해야 합니다.
- CID 이미지는 원본 EML에서 찾을 수 있을 때만 표시됩니다.
- 외부 URL 이미지는 개인정보 및 추적 방지를 위해 기본 차단됩니다.
- 첨부 미리보기는 PDF, 이미지, 텍스트만 지원합니다. Office 문서는 다운로드 후 로컬 프로그램으로 확인합니다.
