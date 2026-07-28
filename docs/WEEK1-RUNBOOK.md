# Week 1 Runbook

## Day 1: Environment and Credentials
- Confirm n8n local instance
- Create Telegram bot
- Create Twilio WhatsApp sandbox setup
- Register owner IDs and whitelist targets

Exit criteria:
- Telegram and WhatsApp both reachable
- Credentials created and stored in n8n

## Day 2: Approval State API
- Import state workflow
- Configure create, update, expire endpoints
- Validate state transitions in controlled tests

Exit criteria:
- Requests can be created and updated
- Terminal states are protected

## Day 3: Ingest and Dispatch
- Import intake workflow
- Configure shared secret validation
- Wire Telegram and WhatsApp outbound prompts

Exit criteria:
- Valid requests fan out to both channels
- Invalid requests are rejected

## Day 4: Decision Handlers
- Import Telegram decision workflow
- Import WhatsApp decision workflow
- Validate whitelist and payload parsing

Exit criteria:
- Approve and reject work from both channels
- Unauthorized senders are blocked

## Day 5: Expiry and Alerting
- Import sweeper workflow
- Set 5-minute schedule
- Test short TTL request expiry

Exit criteria:
- Pending stale requests auto-expire
- Owner receives expiry alerts

## Day 6: End-to-End QA
- Run 3 full scenario cycles
- Approve path, reject path, expiry path
- Capture defects and fix

Exit criteria:
- 3 clean cycles
- No unresolved blocking defects

## Day 7: Release Readiness
- Rotate secrets
- Export backups
- Document known limitations
- Tag v0.1.0

Exit criteria:
- Operational baseline stable
- Handover quality acceptable
