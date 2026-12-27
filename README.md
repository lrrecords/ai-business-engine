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

## Paper Strategy Pipeline

This feature stores strategy ideas and recorded paper trades in Supabase, calculates
performance statistics, and sends qualifying promotion requests through the existing
ntfy approval flow. It is paper-only: it does not place, route, or simulate orders
with any broker, exchange, or prop firm.

### Setup

Run `backend/sql/001_strategies.sql` manually in the Supabase SQL editor. It creates
the strategy, paper-trade, and veto-log tables with row-level security enabled and
no public policies. Set the existing `HERCULES_TOKEN` plus `STRATEGY_SUPABASE_URL`
and `STRATEGY_SUPABASE_SECRET_KEY` on the backend service. The strategy key accepts
either a legacy JWT service-role key or a new `sb_secret_` key and stays server-side.
The strategy pipeline does not fall back to `SUPABASE_URL` or
`SUPABASE_SERVICE_ROLE_KEY`, which may identify a different project.

### API

All strategy routes require `X-Hercules-Token`.

- `GET/POST /api/strategies`; `GET /api/strategies/{id}`
- `GET/POST /api/paper-trades`; `PATCH /api/paper-trades/{id}` (status and/or result)
- `POST /api/veto-log`; `GET /api/veto-log?since=YYYY-MM-DD`
- `GET /api/strategies/{id}/stats` — closed count, win rate, average net result,
  expectancy, and max drawdown. Net result subtracts each trade's `cost_pct`.
- `POST /api/strategies/{id}/promote` — requires 30 closed trades, expectancy
  greater than 0%, and max drawdown below 6%; passing creates an approval request
  and sets the strategy to `pending_approval`.
- `GET /api/strategies/{id}/prop-check` — replays recorded closed trades against
  Stampede Classic 10K rules, using 1% default fixed risk per trade.

The prop check is a local calculation only. `/health` includes the `strategies`
integration flag when all three Supabase tables are reachable.
