# Dashboard App (React + TypeScript)

## Purpose
Production app scaffold for ai-business-engine Command Center V1.1.

Includes:
- Command Center dashboard shell
- Idea Intake widget
- Multi-Business Status section
- Trading Hub preview widget
- Maestro status and command panel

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

## Environment Variables
Create a `.env` file in `frontend/dashboard-app` if you want to override defaults:

```bash
VITE_APPROVAL_GATEWAY_BASE_URL=http://127.0.0.1:8787
VITE_TRIAGE_REPORT_URL=https://github.com/lrrecords/ai-business-engine/blob/main/docs/REPO-TRIAGE-REPORT.md
VITE_AUDIT_TRAIL_URL=https://github.com/lrrecords/ai-business-engine/blob/main/docs/REPO-OPS-RUNBOOK.md
```

Defaults are used automatically when variables are not provided.

## Next Integration Steps
1. Wire approvals and escalations API calls.
2. Connect repo triage summary to generated report metadata.
3. Add workflow health endpoint bindings from n8n run data.
4. Add auth and role-based actions for command widgets.
