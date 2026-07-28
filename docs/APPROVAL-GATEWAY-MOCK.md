# Approval Gateway Mock (Local)

## Purpose
Provide local HTTP endpoints for approval creation and status polling so the n8n workflows can run end-to-end before Telegram/WhatsApp production wiring.

## Location
- Service: `services/approval-gateway-mock/server.js`
- Smoke test: `scripts/test-approval-gateway.ps1`

## Endpoints
- `GET /health`
- `POST /api/approvals`
- `POST /api/approvals/simulate`
- `GET /api/approvals/status?requestId=<id>`
- `POST /api/approvals/<id>/decision`
- `GET /api/approvals`
- `POST /api/escalations`
- `GET /api/escalations`

Simulation fields accepted on create/simulate endpoints:
- `simulateDecision`: `approved` or `rejected`
- `simulateDelaySeconds`: number of seconds before auto-decision

## Run Locally
From repo root:

```powershell
node .\services\approval-gateway-mock\server.js
```

Default host and port:
- `http://127.0.0.1:8787`

Optional environment variables:
- `HOST` (default `127.0.0.1`)
- `PORT` (default `8787`)

## n8n Environment Mapping
Set these values in your n8n workflow environment:

- `APPROVAL_GATEWAY_URL=http://127.0.0.1:8787/api/approvals`
- `APPROVAL_STATUS_URL=http://127.0.0.1:8787/api/approvals/status`
- `ESCALATION_GATEWAY_URL=http://127.0.0.1:8787/api/escalations`

When `ESCALATION_GATEWAY_URL` is set, Flow 08 sends an urgent escalation payload before returning `timed_out`.

## Example Calls
Create approval:

```powershell
Invoke-RestMethod -Method POST -Uri "http://127.0.0.1:8787/api/approvals" -ContentType "application/json" -Body '{"channel":["telegram","whatsapp"],"actionType":"pr_or_deploy","risk":"medium","message":"Approve PR for repo","metadata":{"repo":"lrrecords/ai-business-engine"}}'
```

Approve request:

```powershell
Invoke-RestMethod -Method POST -Uri "http://127.0.0.1:8787/api/approvals/<requestId>/decision" -ContentType "application/json" -Body '{"decision":"approved","reviewer":"owner"}'
```

## Smoke Test
With the server running, execute:

```powershell
pwsh -File .\scripts\test-approval-gateway.ps1
```

Expected output:
- `Approval gateway smoke test passed. requestId=<uuid>`

Timeout simulation test:

```powershell
pwsh -File .\scripts\test-approval-timeout.ps1
```

Expected output:
- `Approval timeout simulation passed. requestId=<uuid> attempts=<n>`

## Notes
- This mock keeps approval records in memory only.
- Restarting the service clears all request state.
- Keep using human approvals for any risky action; this service is for local validation and integration testing.
