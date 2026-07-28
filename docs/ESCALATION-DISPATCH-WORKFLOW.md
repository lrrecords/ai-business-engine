# Escalation Dispatch Workflow (Flow 09)

## Purpose
Route timeout and urgent escalation events to Telegram, WhatsApp, and email with severity-aware defaults.

## File
- `workflows/09-escalation-dispatch.json`

## Webhook
- Path: `escalation-dispatch`
- Method: `POST`
- Response mode: immediate (`onReceived`)

Use this webhook URL as Flow 08 `ESCALATION_GATEWAY_URL` when you want n8n-native escalation fan-out.

## Severity Routing Defaults
- `critical` or `high`: Telegram + WhatsApp + Email
- `medium`: Telegram + Email
- `low`/other: Email only

If request payload contains `channel`, it overrides defaults.

## Required Environment Variables
- `TELEGRAM_ALERT_WEBHOOK_URL`
- `WHATSAPP_ALERT_WEBHOOK_URL`
- `EMAIL_ALERT_WEBHOOK_URL`

Optional upstream mapping:
- `ESCALATION_GATEWAY_URL=<flow09-webhook-url>` in Flow 08 environment

## Payload Contract
Example payload posted by Flow 08 timeout branch:

```json
{
  "severity": "high",
  "channel": ["telegram", "whatsapp"],
  "message": "URGENT: approval timed out for lrrecords/ai-business-engine on branch main.",
  "metadata": {
    "approvalRequestId": "req-123",
    "pollAttempt": 6,
    "risk": "medium",
    "deployTarget": "none"
  }
}
```

## Notes
- If a channel URL is missing, that channel is skipped.
- This workflow is transport-agnostic: point URLs to your Telegram/Twilio/email relay endpoints.
- For local testing, keep Flow 08 `ESCALATION_GATEWAY_URL` pointing at the mock endpoint until external relays are ready.
