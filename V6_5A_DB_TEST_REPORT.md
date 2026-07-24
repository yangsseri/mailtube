# MailTube V6.5A DB integration test report

## Result

- Python syntax check: PASS
- Parser and authenticated Moira image tests: 7 passed
- `run_download.bat`: unchanged

## Added database objects

- `mail_message_metadata.image_status`
- `mail_inline_download`
- `mail_inline_image`

## Test limitation

A live PostgreSQL instance and the real Moira login endpoint were not available in the build environment. The included SQL is idempotent and must be applied on a test database with `upgrade_v6_5A.bat` before operational testing.
