# Dashboard App (React + TypeScript)

## Purpose
Production app scaffold for ai-business-engine Command Center V1.1.

Includes:
- Command Center dashboard shell
- Idea Intake widget
- Multi-Business Status section
- Trading route with Intellectia-style widget layout
- Maestro status and command panel
- Integration Status panel (live/mock/stub visibility)

## Run Locally
From repository root:

```powershell
cd frontend/dashboard-app
npm install
npm run dev
```

Open the local URL printed by Vite (usually `http://localhost:5173`).

## Production Build
```powershell
cd frontend/dashboard-app
npm run build
npm run preview
```

## Tests
```powershell
cd frontend/dashboard-app
npm run test
```

Current coverage includes app shell routing/navigation render checks.

## Environment Variables
Create a `.env` file in `frontend/dashboard-app` if you want to override defaults:

```bash
VITE_APPROVAL_GATEWAY_BASE_URL=http://127.0.0.1:8787
VITE_TRIAGE_REPORT_URL=https://github.com/lrrecords/ai-business-engine/blob/main/docs/REPO-TRIAGE-REPORT.md
VITE_AUDIT_TRAIL_URL=https://github.com/lrrecords/ai-business-engine/blob/main/docs/REPO-OPS-RUNBOOK.md
VITE_TRIAGE_SUMMARY_URL=/data/repo-triage-summary.json
VITE_WORKFLOW_HEALTH_URL=/data/workflow-health-summary.json
VITE_TRADING_DASHBOARD_URL=/data/trading-dashboard.json
VITE_GATEWAY_POLL_INTERVAL_MS=15000
```

Defaults are used automatically when variables are not provided.

## Next Integration Steps
1. Replace static local JSON snapshots with n8n-generated API endpoints.
2. Add auth and role-based actions for command widgets.
3. Expand Approvals, Portfolio, Trading, and Audit routes with dedicated widgets.
4. Add component-level tests for live data loading and fallback states.

## Deploy via Docker (Railway-ready)
```powershell
cd frontend/dashboard-app
docker build -t ai-business-dashboard .
docker run -p 8080:8080 ai-business-dashboard
```

Then open `http://localhost:8080`.
