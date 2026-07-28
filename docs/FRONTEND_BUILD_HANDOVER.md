# FRONTEND_BUILD_HANDOVER

## Objective
Ship a mobile-first command center for ai-business-engine that supports approval-gated operations, multi-business oversight, idea-to-build intake, trading expansion, and Maestro control.

## Build Scope (V1.1)
1. Command Center with 4 new widgets:
- Idea Intake (business and app ideas)
- Multi-Business Status
- Trading Hub preview and deep link
- Maestro Status and Commands
2. Approvals Queue
3. Workflow Health
4. Escalations and Incidents
5. Repo Intelligence snapshot
6. Audit Trail timeline

## User Outcomes
1. Owner can approve/reject high-risk actions in under 60 seconds.
2. Owner can see all businesses and active issues in one screen.
3. Owner can submit new business/app ideas directly into agent pipelines.
4. Owner can monitor Maestro and run safe commands through approval gates.
5. Trading intelligence is visible while remaining paper/sim first.

## Information Architecture
1. Command Center
2. Approvals
3. Businesses
4. Maestro
5. Trading Hub
6. Workflow Health
7. Escalations
8. Audit Trail
9. Settings

## Command Center Layout
### Row A: Critical Ops
- Pending approvals
- Timed-out approvals (24h)
- Escalations open
- Workflow success rate

### Row B: Build and Operate
- Idea Intake widget
- Multi-Business Status board
- Maestro Status and Commands

### Row C: Expansion and Intelligence
- Trading Hub preview
- Repo triage summary
- Daily execution impact

## Widget Contracts
### 1) Idea Intake
Fields:
- title
- businessId
- type (business|app|automation)
- problem
- desiredOutcome
- priority (low|medium|high)
- risk (low|medium|high)
- deploymentMode (local|cloud|draft-only)

Actions:
- Submit idea
- Send to triage
- Create approval request for build/deploy

### 2) Multi-Business Status
Fields:
- businessId
- name
- revenueTrend
- automationHealth
- openIncidents
- riskScore
- lastAgentActionAt

Actions:
- Pause business automations
- Trigger business digest
- Escalate business incident

### 3) Trading Hub Preview
Fields:
- mode (paper|live)
- strategyCount
- alerts
- pnlSnapshot
- riskExposure

Actions:
- Open Trading section
- Run simulation
- Request promotion from paper to live (approval required)

### 4) Maestro Status and Commands
Fields:
- serviceStatus
- queueDepth
- activeCampaigns
- failedJobs
- lastSyncAt

Actions:
- Run Maestro sync
- Trigger label ops routine
- Open Maestro incident

## Existing Back-End Endpoints to Use First
- `POST /api/approvals`
- `GET /api/approvals/status?requestId=...`
- `POST /api/approvals/<id>/decision`
- `POST /api/escalations`
- `GET /api/escalations`

n8n routes:
- `webhook/repo-triage`
- `webhook/approval-gated-pr-deploy`
- `webhook/escalation-dispatch`

## Frontend Architecture Recommendation
- App shell: React + Vite + TypeScript
- Data layer: TanStack Query
- Styling: CSS variables + modular components (no utility-only lock-in)
- Charts: Lightweight chart library for KPI and trading mini-panels
- State domains:
  - approvals
  - escalations
  - workflows
  - businesses
  - ideas
  - maestro
  - trading

## UX and Visual Direction
- Headline typography: Space Grotesk
- Metrics typography: IBM Plex Mono
- Body typography: Source Sans 3
- Visual style: editorial industrial with high contrast and clear severity states
- Motion: stagger reveal and urgency pulse only on high severity cards
- Mobile behavior: bottom action rail for approve/reject/escalate

## Guardrails (Non-Negotiable)
1. No high-risk action without explicit approval path.
2. No silent failures; every failed dispatch visible in UI.
3. Trading defaults to paper/sim.
4. Every command action must link to an audit record.

## Sprint Plan (7 Days)
1. Day 1: App shell, design tokens, responsive layout
2. Day 2: Command Center with static data
3. Day 3: Approvals and escalations live wiring
4. Day 4: Idea Intake + Multi-Business pages
5. Day 5: Maestro + Trading preview sections
6. Day 6: Workflow Health + Audit timeline
7. Day 7: QA, mobile polish, rollout checklist

## Acceptance Criteria
1. Idea can be submitted, tracked, and escalated.
2. Business cards show live status and support actions.
3. Maestro widget reports status and executes safe commands.
4. Trading widget shows paper-mode state and routes correctly.
5. Timeout escalation appears in UI within one refresh cycle.
6. Mobile operator can complete approval flow in <= 3 taps.

## Deliverables for Frontend Builder
1. This handover doc
2. Taskade board template
3. Visual prototype in `frontend/dashboard-prototype`
4. API contract stubs for mock and n8n routes
