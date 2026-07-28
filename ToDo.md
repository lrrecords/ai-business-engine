# Human-in-the-loop ToDo

## Setup
- [ ] Create local repo and push to GitHub
- [ ] Confirm n8n is running
- [ ] Configure Telegram bot and owner chat ID
- [ ] Configure Twilio WhatsApp sandbox and owner number
- [ ] Store credentials in n8n securely

## Week 1 Build
- [ ] Import and configure Approval State API workflow
- [ ] Import and configure Approval Ingest and Dispatch workflow
- [ ] Import and configure Telegram Decision Handler workflow
- [ ] Import and configure WhatsApp Decision Handler workflow
- [ ] Import and configure Approval Expiry Sweeper workflow

## Security
- [ ] Set shared approval secret
- [ ] Set HMAC secret
- [ ] Whitelist owner Telegram account
- [ ] Whitelist owner WhatsApp sender number
- [ ] Verify duplicate decisions are ignored
- [ ] Verify unauthorized sender actions are blocked

## Validation
- [ ] Test approve from Telegram
- [ ] Test reject from Telegram
- [ ] Test approve from WhatsApp
- [ ] Test reject from WhatsApp
- [ ] Test expiry timeout path
- [ ] Validate audit events written for each transition

## Go-live Gate
- [ ] Complete 3 clean end-to-end test cycles
- [ ] Rotate all secrets once
- [ ] Export workflow backups
- [ ] Tag release v0.1.0

## Daily Operations
- [ ] Review pending approvals
- [ ] Review failed executions
- [ ] Review expired requests
- [ ] Approve only requests with rollback notes
- [ ] Capture one improvement task for tomorrow
