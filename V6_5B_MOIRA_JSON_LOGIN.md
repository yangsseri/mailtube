# MailTube V6.5B - Moira JSON login

Confirmed Moira authentication flow:

- POST `/api/login`
- `Content-Type: application/json`
- JSON fields: `username`, `password`, `captcha`, `returnUrl`
- Successful response: `code=200`, `message=OK`
- Authentication cookie: `GOSSOcookie`
- Inline images: `/resources/images/mail/inline/...`

Recommended `.env`:

```env
MOIRA_IMAGE_ENABLED=true
MOIRA_BASE_URL=https://moira.ksnet.co.kr
MOIRA_AUTH_TYPE=json
MOIRA_LOGIN_PATH=/api/login
MOIRA_USERNAME_FIELD=username
MOIRA_PASSWORD_FIELD=password
MOIRA_LOGIN_EXTRA_FORM=captcha=&returnUrl=
```

Changes:

- JSON login and AJAX headers added.
- Login response and `GOSSOcookie` are verified.
- Login/download failures are recorded as failed image download events.
- A failed inline image no longer fails the whole EML parse; the original image URL remains in the HTML.
