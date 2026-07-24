# MailTube V6.5A test report

Test date: 2026-07-22

## Passed

- Python compile check: `src`, `search_service`, and `tests`
- Existing parser tests: 3 passed
- New Moira image tests: 4 passed
  - form login with hidden CSRF field and session cookie
  - authenticated image GET
  - HTML `src` rewrite to CID
  - parser attachment creation with forced blob persistence
  - external-host request blocking
  - mandatory failure for same-origin non-image response

Focused result: `7 passed`.

## Environment limitation

The complete existing suite was not executed in this Linux build container because the project package contains Windows wheels and the container does not have `psycopg` and `paramiko` installed. The affected untouched tests failed during import, not from V6.5A assertions.

## Required on-site test

The real Moira login URL and form field names are not visible from the source package. Confirm these in the KSNET environment and set `.env` before testing one date.
