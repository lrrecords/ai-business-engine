# Security Controls

## Required
- Shared secret on intake endpoint
- HMAC signature for callback payloads
- Channel whitelist for Telegram and WhatsApp
- Decision idempotency
- Request expiry and timeout
- Audit event retention

## Recommended
- Rotate secrets monthly
- Separate test and production credentials
- Restrict n8n access behind auth and VPN
- Export encrypted workflow backups weekly

## Forbidden
- Executing high-risk actions without approval
- Disabling whitelist checks
- Hardcoding real credentials in repo
- Silent retries for money-moving actions
