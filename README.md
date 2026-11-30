# AI Business Engine

## Purpose
Build a human-approved, agent-driven business automation system so execution is automated while risk, legal, and financial control stay with the owner.

## Operating Model
- Automation-first for repetitive work
- Human-in-the-loop for high-risk actions
- Daily operator time target: 10 to 20 minutes
- Mobile-first approvals through Telegram and WhatsApp

## Current Phase
Week 1 Foundation:
- Approval request intake
- Centralized approval state tracking
- Telegram decision path
- WhatsApp decision path
- Expiry and alerting path
- Audit events for traceability

## Core Principles
- No high-risk execution without explicit approval
- No silent failure paths
- Immutable event history for all decisions
- Every approval request must include rollback guidance

## Stack
- Orchestration: n8n
- Messaging approvals: Telegram + WhatsApp (Twilio)
- Hosting: local first, cloud optional
- Repo: GitHub

## Outcomes Expected
- Faster execution with less screen time
- Better control and fewer manual bottlenecks
- Repeatable workflows for business growth

## Next Build Priorities
1. Research Agent workflow
2. Daily CEO digest workflow
3. Offer validation workflow
4. Revenue reporting workflow
5. Paper-trading sandbox only (no live trading automation)

## Stripe sales + DIY onboarding (HerculesOS backend)
`backend/stripe_sales.py` turns Stripe events into phone pings:
- Any checkout → "💰 Sale: <name> — A$12.00" on ntfy, with an "Open in Stripe" button.
- An **Artist Page DIY** checkout (Payment Link listed in `STRIPE_DIY_PAYMENT_LINKS`) also creates a Hercules approval: "Send DIY portal invite to <email>?". Tap **YES** and the backend sends the Supabase artist-portal invite. Tap **NO** and nothing happens.
- A cancelled subscription → "📉 Subscription cancelled".

Set up (once): add the variables in `backend/.env.example` to the Railway service, then in Stripe → Developers → Webhooks add the endpoint `https://<hercules-backend>/api/stripe/webhook` with events `checkout.session.completed` and `customer.subscription.deleted`, and copy its signing secret into `STRIPE_WEBHOOK_SECRET`. `/health` shows `stripe_webhook` and `supabase_invite` as `true` when both are configured.

Note: approvals live in memory. If Railway redeploys before you tap YES, the approval is gone: resend the event from Stripe (Webhooks → event → Resend).

### How to verify
1. `cd backend && pip install -r requirements.txt -r requirements-dev.txt && pytest -q` (no network needed).
2. Local end-to-end with the Stripe CLI in test mode: `stripe listen --forward-to localhost:8000/api/stripe/webhook`, put the printed `whsec_...` into `.env`, run `uvicorn hercules_os:app --port 8000`, then `stripe trigger checkout.session.completed`. You should get one ntfy ping.

## Integration Docs
- Repo catalog: docs/REPO-INTEGRATION-CATALOG.md
- Repo triage report: docs/REPO-TRIAGE-REPORT.md
- Repo intake protocol: docs/REPO-INTAKE-PROTOCOL.md
- Phase 1 n8n orchestration specs: docs/PHASE1-N8N-ORCHESTRATION-SPECS.md
- Approval gateway mock: docs/APPROVAL-GATEWAY-MOCK.md
- Escalation dispatch workflow: docs/ESCALATION-DISPATCH-WORKFLOW.md
- Frontend build handover: docs/FRONTEND_BUILD_HANDOVER.md
- Taskade frontend template: docs/taskade-frontend-build-template.csv
- Dashboard prototype: frontend/dashboard-prototype/README.md
- Dashboard app (React + TS): frontend/dashboard-app/README.md
- Frontend deployment guide: docs/FRONTEND_DEPLOYMENT_GUIDE.md
- Repo ops runbook: docs/REPO-OPS-RUNBOOK.md
- Agent ecosystem: docs/AGENT-ECOSYSTEM.md
- OpenManus adapter: agents/openmanus-adapter.md
- mini-swe-agent adapter: agents/mini-swe-agent-adapter.md
- Vision notes: docs/SPEECH-TO-VISION.md
