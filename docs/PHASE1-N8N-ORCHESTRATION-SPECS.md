# Phase 1 n8n Orchestration Specs

## Purpose
Define the first three automation workflows requested:
- Repo scanner flow
- Repo triage flow
- Approval-gated PR/deploy flow

These templates are designed for local-first execution with human approvals for risky actions.

## Workflow Files
- `workflows/06-repo-scanner.json`
- `workflows/07-repo-triage.json`
- `workflows/08-approval-gated-pr-deploy.json`
- `workflows/09-escalation-dispatch.json`

## Import Order
1. `06-repo-scanner.json`
2. `07-repo-triage.json`
3. `08-approval-gated-pr-deploy.json`
4. `09-escalation-dispatch.json`

Import from n8n: Workflows > Import from File.

## Required Environment Variables
Set these in your n8n environment or credentials:

- `WORKSPACE_PATH`: absolute path to this repo (example: `C:\\Users\\brett\\ai-business-engine`)
- `STARRED_OUTPUT_PATH`: path to starred repo export JSON (default `docs/starred-repos.json`)
- `TRIAGE_REPORT_PATH`: path to triage markdown output (default `docs/REPO-TRIAGE-REPORT.md`)
- `REPO_SCANNER_WEBHOOK_URL`: full URL for `07-repo-triage` webhook
- `APPROVAL_GATEWAY_URL`: endpoint that creates approval requests for Telegram + WhatsApp
- `APPROVAL_STATUS_URL`: endpoint that returns approval status by request ID
- `ESCALATION_GATEWAY_URL`: endpoint for urgent timeout escalation notifications
- `TELEGRAM_ALERT_WEBHOOK_URL`: Telegram alert relay endpoint used by Flow 09
- `WHATSAPP_ALERT_WEBHOOK_URL`: WhatsApp alert relay endpoint used by Flow 09
- `EMAIL_ALERT_WEBHOOK_URL`: Email alert relay endpoint used by Flow 09

Local mock defaults for immediate testing:
- `APPROVAL_GATEWAY_URL=http://127.0.0.1:8787/api/approvals`
- `APPROVAL_STATUS_URL=http://127.0.0.1:8787/api/approvals/status`
- `ESCALATION_GATEWAY_URL=http://127.0.0.1:8787/api/escalations`
- See `docs/APPROVAL-GATEWAY-MOCK.md` for setup and smoke tests.

n8n-native escalation routing option:
- Set `ESCALATION_GATEWAY_URL` to Flow 09 webhook URL (`/webhook/escalation-dispatch`)
- Configure channel relays for Flow 09 in `TELEGRAM_ALERT_WEBHOOK_URL`, `WHATSAPP_ALERT_WEBHOOK_URL`, and `EMAIL_ALERT_WEBHOOK_URL`
- See `docs/ESCALATION-DISPATCH-WORKFLOW.md` for payload and routing details.

## Flow 1: Repo Scanner
File: `workflows/06-repo-scanner.json`

### Behavior
- Triggered manually or every 24 hours.
- Runs `scripts/github-starred-sync.ps1` to refresh starred repo data.
- Reads and parses `docs/starred-repos.json`.
- Posts parsed payload to Repo Triage webhook.

### Main Nodes
- `Manual Trigger`
- `Daily Scan`
- `Set Scanner Config`
- `Sync Starred Repos` (Execute Command)
- `Read Starred JSON`
- `Parse Starred Data`
- `Send To Repo Triage` (HTTP POST)

## Flow 2: Repo Triage
File: `workflows/07-repo-triage.json`

### Behavior
- Accepts payload from Repo Scanner via webhook `repo-triage`.
- Runs `scripts/repo-triage.ps1`.
- Reads and parses the generated triage report.
- If there are integration candidates, creates an approval request for batch integration review.

### Main Nodes
- `Repo Scan Input` (Webhook)
- `Set Triage Paths`
- `Run Triage Script` (Execute Command)
- `Read Triage Report`
- `Parse Triage Summary`
- `Needs Approval?`
- `Request Integration Approval`
- `Webhook Response`

## Flow 3: Approval-Gated PR/Deploy
File: `workflows/08-approval-gated-pr-deploy.json`

### Behavior
- Accepts change proposals via webhook `approval-gated-pr-deploy`.
- Validates payload and checks `requiresApproval`.
- Sends Telegram + WhatsApp approval request for risky actions.
- Polls approval status with exponential backoff and max-attempt timeout.
- On timeout, sends an urgent escalation notification if `ESCALATION_GATEWAY_URL` is configured.
- If approved, prepares branch and optionally runs deploy command.
- Responds with approved/rejected/timed_out status.

### Main Nodes
- `Change Proposal Input` (Webhook)
- `Validate Proposal`
- `Requires Approval?`
- `Request Human Approval`
- `Initialize Poll State`
- `Wait Before Poll`
- `Poll Approval Status`
- `Evaluate Poll Result`
- `Approved?`
- `Rejected?`
- `Timed Out?`
- `Continue Polling?`
- `Prepare Branch`
- `Deploy Requested?`
- `Execute Deploy`
- `Respond Approved`
- `Respond Rejected`
- `Respond Timed Out`

## Flow 4: Escalation Dispatch
File: `workflows/09-escalation-dispatch.json`

### Behavior
- Accepts escalation events via webhook `escalation-dispatch`.
- Normalizes severity and channel intent.
- Applies severity defaults when channel override is absent.
- Dispatches alert payloads to Telegram/WhatsApp/email relay endpoints.

### Main Nodes
- `Escalation Input` (Webhook)
- `Normalize Escalation`
- `Send Telegram?` -> `Dispatch Telegram`
- `Send WhatsApp?` -> `Dispatch WhatsApp`
- `Send Email?` -> `Dispatch Email`

## Payload Contract: Flow 3 Input
Example webhook payload:

```json
{
  "repo": "lrrecords/ai-business-engine",
  "branch": "main",
  "changeSummary": "Update triage policy and docs",
  "risk": "medium",
  "requiresApproval": true,
  "maxPollAttempts": 6,
  "pollBaseDelaySeconds": 15,
  "maxBackoffSeconds": 120,
  "simulateDecision": "approved",
  "simulateDelaySeconds": 45,
  "deployTarget": "none",
  "deployCommand": "echo deploy placeholder"
}
```

## Approval Policy Notes
- Default path is approval-required.
- Use `requiresApproval=false` only for low-risk read-only tasks.
- Keep production deploys approval-gated.
- Keep trading-related actions in paper/sim mode only.

## Validation Checklist
1. Import all 4 workflows in order.
2. Configure env vars.
3. Run `06 Repo Scanner` manually.
4. Confirm `07 Repo Triage` receives payload and writes report.
5. Send test payload to `08 Approval-Gated PR Deploy` webhook.
6. Verify approval request appears in Telegram + WhatsApp.
7. Verify approved and rejected branches both return correct webhook responses.
