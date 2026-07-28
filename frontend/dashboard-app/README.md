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

## Next Integration Steps
1. Wire approvals and escalations API calls.
2. Connect repo triage summary to generated report metadata.
3. Add workflow health endpoint bindings from n8n run data.
4. Add auth and role-based actions for command widgets.
