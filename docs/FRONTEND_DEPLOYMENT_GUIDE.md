# Frontend Deployment Guide

This guide gets the Command Center dashboard live fast.

## Option 1: Railway (recommended first)

Best for a quick public URL you can embed anywhere.

1. Push latest code to GitHub.
2. In Railway, create New Project from GitHub repo.
3. Set root directory to `frontend/dashboard-app`.
4. Choose Docker deployment (Railway auto-detects `Dockerfile`).
5. Add environment variables:
   - `VITE_APPROVAL_GATEWAY_BASE_URL`
   - `VITE_TRIAGE_SUMMARY_URL`
   - `VITE_WORKFLOW_HEALTH_URL`
   - `VITE_GATEWAY_POLL_INTERVAL_MS`
6. Deploy and copy the generated Railway domain.

## Option 2: lrrecord.com.au embed (fast visual rollout)

Use this once Railway URL is live.

1. In your site builder, add an embed/HTML block.
2. Paste iframe:

```html
<iframe
  src="https://YOUR-RAILWAY-URL"
  title="AI Business Engine Command Center"
  width="100%"
  height="1100"
  style="border:0; border-radius:12px;"
  loading="lazy"
></iframe>
```

3. Publish the page.
4. If the builder supports responsive wrappers, set iframe to full-width and min-height 900px.

## Option 3: Taskade (embed/link workflow)

Taskade is best as a command hub linking to the dashboard.

1. Add a Taskade project widget or embed block if available in your workspace plan.
2. Use the Railway dashboard URL as the target.
3. Keep the approval and incident cards in Taskade, but use the web dashboard for real-time ops view.

## Local Demo (ASAP)

Run this now for immediate preview:

```powershell
cd frontend/dashboard-app
npm install
npm run dev
```

Open `http://localhost:5173`.

## Human-in-the-loop tasks you still need to complete

These are owner/security tasks and should be done before production automation:

1. Telegram bot production token + approved admin chat IDs.
2. WhatsApp production sender (Twilio or BSP) + approved recipient list.
3. n8n production credentials and webhook secrets.
4. Approval policy definition by risk level (what can auto-run vs requires approval).
5. Escalation policy: timeout threshold, severity mapping, who gets pinged.
6. Domain and CORS policy for frontend -> gateway API in production.

## Suggested rollout sequence

1. Deploy frontend to Railway.
2. Embed on lrrecord.com.au.
3. Connect gateway and n8n prod endpoints.
4. Run paper-mode ops for 3-7 days.
5. Tighten approval policies based on real incident data.
