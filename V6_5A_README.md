# MailTube V6.5A - Moira inline image collection

## Scope

V6.5A changes only the parser/image path.

- `run_download.bat`: unchanged; SFTP EML download only.
- `run_parser.bat`: parses EML and, when enabled, logs in to Moira and collects same-host images referenced by HTML.
- Collected image URLs are rewritten to `cid:mailtube-remote-...`.
- Collected image bytes are stored in the attachment blob store and rendered by the existing Django inline-image endpoint.
- If a referenced Moira image cannot be collected, parsing fails and the manifest remains `parse_failed` for a later retry. This implements mandatory collection.
- External hosts are never requested. Redirects to another host are blocked.

## Configuration

Add to `.env`:

```env
MOIRA_IMAGE_ENABLED=true
MOIRA_BASE_URL=https://moira.ksnet.co.kr
MOIRA_USERNAME=archive-user
MOIRA_PASSWORD=change-me
MOIRA_AUTH_TYPE=form
MOIRA_LOGIN_PATH=/actual-login-path
MOIRA_USERNAME_FIELD=actual-id-field
MOIRA_PASSWORD_FIELD=actual-password-field
MOIRA_LOGIN_EXTRA_FORM=
MOIRA_VERIFY_SSL=true
MOIRA_IMAGE_TIMEOUT=30
MOIRA_IMAGE_MAX_BYTES=20971520
MOIRA_IMAGE_RETRY_COUNT=3
MOIRA_IMAGE_RETRY_WAIT_SECONDS=2
MOIRA_IMAGE_STORE_DIR=D:/mailtube_inline_store
```

The login URL and form field names must be confirmed in the Moira environment. Do not put real credentials in source control.

## Test sequence

1. Back up the program folder and database.
2. Extract V6.5A to a separate test folder.
3. Copy the existing `.env`, then add the settings above.
4. Test one known date with a small parser limit:

```bat
run_parser.bat --date YYYYMMDD
```

5. Check `logs/parser.log` and the relevant message HTML in the web UI.
6. Verify that the image file exists under `MOIRA_IMAGE_STORE_DIR`.
7. After successful testing, run reparsing for the required date:

```bat
run_reparse.bat YYYYMMDD
```

No database schema change is required for V6.5A.
