# Changed files in V6.3.5

- `web/mailarchive/views.py`
  - Adds display-ready sender and recipient lists (`from_display`, `to_display`) with employee names when account mapping exists.
- `web/mailarchive/templates/mailarchive/search.html`
  - Replaces the search result columns `직원 / 상대방` with `로부터 / 에게`.
  - Shows the actual From and To addresses regardless of sent/received direction.
- `upgrade_v6_3_5.bat`
  - Applies the web display update without schema migration or mail reparse.
