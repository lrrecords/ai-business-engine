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
