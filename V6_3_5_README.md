# V6.3.5 - From / To display update

## What changed

The search result list now shows:

- **로부터**: the message `From` address
- **에게**: the message `To` address list

Where an address is mapped to an employee account, it is displayed as `이름 (메일주소)`. Unmapped external addresses are displayed as the email address only.

The previous direction badge (`송신`, `수신`) remains unchanged.

## Upgrade

1. Stop the web service.
2. Extract this package over the existing installation.
3. Run `upgrade_v6_3_5.bat`.
4. Start the web service and refresh the browser with `Ctrl+F5`.

No database schema change and no mail reparse are required.
