"""
Hercules OS — backend API for the Hercules Command Centre.

Runs on Railway. Keeps secrets server-side (Anthropic key never touches the browser).

Endpoints
  GET  /health                          public   — liveness + which integrations are configured
  POST /api/validate-idea               token    — Claude business-idea validation
  GET  /api/approvals                   token    — list approvals (newest first)
  POST /api/approvals                   token    — create approval + push to phone via ntfy
  GET  /api/approvals/{id}/decide       signed   — ntfy YES/NO button target (HMAC-signed link)
  POST /api/approvals/{id}/decide       signed   — same, for ntfy "http" actions
  POST /api/stripe/webhook              stripe   — Stripe sale ping + DIY portal-invite approval
                                                   (see stripe_sales.py; auth = Stripe-Signature)

Auth
  /api/* needs header  X-Hercules-Token: <HERCULES_TOKEN>
  /decide links carry an HMAC signature, so they work from a phone tap with no login.
  /api/stripe/webhook is verified with STRIPE_WEBHOOK_SECRET only.

Run locally:   uvicorn hercules_os:app --reload --port 8000
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Awaitable, Callable, Literal, Optional

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

import stripe_sales
from octobot_client import OctoBotClient

VERSION = "0.3.0"

# ── Config (all from environment / Railway variables) ──────────────────────
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5")
HERCULES_TOKEN = os.getenv("HERCULES_TOKEN", "")
HMAC_SECRET = os.getenv("HMAC_SECRET", "")
NTFY_SERVER = os.getenv("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "")
NTFY_TOKEN = os.getenv("NTFY_TOKEN", "")  # optional, only for protected topics
N8N_DECISION_WEBHOOK = os.getenv("N8N_DECISION_WEBHOOK", "")  # optional
OCTOBOT_URL = os.getenv("OCTOBOT_URL", "https://octobot-production-c0b9.up.railway.app")
OCTOBOT_PASSWORD = os.getenv("OCTOBOT_PASSWORD", "")
PUBLIC_URL = os.getenv(
    "PUBLIC_URL",
    f"https://{os.getenv('RAILWAY_PUBLIC_DOMAIN')}" if os.getenv("RAILWAY_PUBLIC_DOMAIN") else "http://localhost:8000",
).rstrip("/")
ALLOWED_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "ALLOWED_ORIGINS",
        "https://hercules.lrrecords.com.au,https://dashboard-prototype-five-azure.vercel.app,"
        "http://localhost:5500,http://127.0.0.1:5500,http://localhost:8080",
    ).split(",")
    if o.strip()
]

app = FastAPI(title="Hercules OS", version=VERSION)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-Hercules-Token"],
)

# In-memory store. Survives until the next Railway redeploy — fine for v0.1.
# Move to Supabase/Redis when approvals need to outlive a restart.
APPROVALS: dict[str, dict] = {}
OCTOBOT = OctoBotClient(OCTOBOT_URL, OCTOBOT_PASSWORD)

# Approval side effects, keyed by approval["action"]["type"]. Run once, on YES only.
# Only server-side code (e.g. the Stripe webhook) sets "action"; ApprovalIn can't.
ON_APPROVE: dict[str, Callable[[dict], Awaitable[dict]]] = {}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── Auth helpers ───────────────────────────────────────────────────────────
def require_token(x_hercules_token: Optional[str] = Header(default=None)) -> None:
    if not HERCULES_TOKEN:
        raise HTTPException(503, "HERCULES_TOKEN not set on the server")
    if not x_hercules_token or not hmac.compare_digest(x_hercules_token, HERCULES_TOKEN):
        raise HTTPException(401, "Bad or missing X-Hercules-Token")


def sign(approval_id: str, decision: str) -> str:
    return hmac.new(HMAC_SECRET.encode(), f"{approval_id}:{decision}".encode(), hashlib.sha256).hexdigest()[:32]


def check_sig(approval_id: str, decision: str, sig: str) -> None:
    if not HMAC_SECRET:
        raise HTTPException(503, "HMAC_SECRET not set on the server")
    if not hmac.compare_digest(sign(approval_id, decision), sig or ""):
        raise HTTPException(403, "Invalid signature")


# ── Health ─────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "hercules-os",
        "version": VERSION,
        "time": now_iso(),
        "integrations": {
            "anthropic": bool(ANTHROPIC_API_KEY),
            "ntfy": bool(NTFY_TOPIC),
            "auth": bool(HERCULES_TOKEN),
            "signed_links": bool(HMAC_SECRET),
            "n8n_forward": bool(N8N_DECISION_WEBHOOK),
            "octobot": OCTOBOT.configured,
            "stripe_webhook": bool(stripe_sales.STRIPE_WEBHOOK_SECRET),
            "supabase_invite": bool(stripe_sales.SUPABASE_URL and stripe_sales.SUPABASE_SERVICE_ROLE_KEY),
        },
    }


@app.get("/")
def root():
    return {"service": "hercules-os", "version": VERSION, "docs": "/docs", "health": "/health"}


# ── Idea validation (Claude) ───────────────────────────────────────────────
class IdeaIn(BaseModel):
    idea: str = Field(min_length=3, max_length=4000)


VALIDATION_PROMPT = """You are a business validation AI for an Australian entrepreneur based in Perth, WA.
He is a solo operator: record label owner, music producer, product builder. Bootstrap budget, no new subscriptions.
Evaluate this business idea and respond ONLY with valid JSON (no markdown, no preamble).

Idea: {idea}

Return exactly this JSON shape:
{{
  "verdict": "VALIDATED" | "NEEDS_TWEAK" | "REJECTED",
  "summary": "2-3 sentence assessment",
  "market_size": "e.g. $2.1B AUS market",
  "competition": "Low / Medium / High",
  "startup_cost": "e.g. $500-2,000 AUD",
  "monthly_potential": "e.g. $2,000-8,000/mo AUD",
  "time_to_revenue": "e.g. 2-4 weeks",
  "next_action": "One concrete first step"
}}"""


@app.post("/api/validate-idea", dependencies=[Depends(require_token)])
async def validate_idea(body: IdeaIn):
    if not ANTHROPIC_API_KEY:
        raise HTTPException(503, "ANTHROPIC_API_KEY not set on the server")
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": ANTHROPIC_MODEL,
                "max_tokens": 1000,
                "messages": [{"role": "user", "content": VALIDATION_PROMPT.format(idea=body.idea)}],
            },
        )
    if r.status_code != 200:
        raise HTTPException(502, f"Anthropic API error {r.status_code}: {r.text[:300]}")
    text = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise HTTPException(502, "Model did not return JSON")
    try:
        result = json.loads(match.group(0))
    except json.JSONDecodeError:
        raise HTTPException(502, "Model returned invalid JSON")
    result["model"] = ANTHROPIC_MODEL
    return result


# ── Approvals (ntfy → phone → signed link → decision) ──────────────────────
class ApprovalIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    detail: str = Field(default="", max_length=2000)
    risk: Literal["low", "medium", "high"] = "medium"
    source: str = Field(default="dashboard", max_length=60)  # e.g. n8n workflow name
    rollback: str = Field(default="", max_length=500)


def decide_url(approval_id: str, decision: str) -> str:
    return f"{PUBLIC_URL}/api/approvals/{approval_id}/decide?d={decision}&sig={sign(approval_id, decision)}"


async def push_ntfy(a: dict) -> dict:
    if not NTFY_TOPIC:
        return {"sent": False, "reason": "NTFY_TOPIC not set"}
    msg = a["detail"] or a["title"]
    if a["rollback"]:
        msg += f"\n\nRollback: {a['rollback']}"
    msg += f"\n\nRisk: {a['risk'].upper()} · from {a['source']}"
    # JSON publish (POST to server root) — supports emoji/unicode, unlike header-based publish.
    payload = {
        "topic": NTFY_TOPIC,
        "title": f"Hercules approval: {a['title']}"[:250],
        "message": msg,
        "priority": {"low": 3, "medium": 4, "high": 5}[a["risk"]],
        "tags": ["robot"],
        # "view" actions open the signed link in the phone browser — works even when
        # ntfy's background "http" actions are blocked by Android battery settings.
        "actions": [
            {"action": "view", "label": "✅ YES", "url": decide_url(a["id"], "approve"), "clear": True},
            {"action": "view", "label": "❌ NO", "url": decide_url(a["id"], "reject"), "clear": True},
        ],
    }
    headers = {"Authorization": f"Bearer {NTFY_TOKEN}"} if NTFY_TOKEN else {}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(NTFY_SERVER, json=payload, headers=headers)
        return {"sent": r.status_code == 200, "status": r.status_code}
    except httpx.HTTPError as e:
        return {"sent": False, "reason": str(e)}


@app.get("/api/approvals", dependencies=[Depends(require_token)])
def list_approvals(status: Optional[str] = None):
    items = sorted(APPROVALS.values(), key=lambda a: a["created_at"], reverse=True)
    if status:
        items = [a for a in items if a["status"] == status]
    return {"count": len(items), "items": items}


async def create_approval_record(fields: dict, action: Optional[dict] = None) -> dict:
    """Shared by POST /api/approvals and server-side callers (Stripe webhook)."""
    a = {
        "id": uuid.uuid4().hex[:12],
        **ApprovalIn(**fields).model_dump(),
        "status": "pending",
        "created_at": now_iso(),
        "decided_at": None,
        "history": [{"at": now_iso(), "event": "created"}],
    }
    if action:
        a["action"] = action
    APPROVALS[a["id"]] = a
    a["ntfy"] = await push_ntfy(a)
    return a


@app.post("/api/approvals", dependencies=[Depends(require_token)])
async def create_approval(body: ApprovalIn):
    return await create_approval_record(body.model_dump())


async def apply_decision(approval_id: str, d: str, sig: str) -> dict:
    if d not in ("approve", "reject"):
        raise HTTPException(400, "d must be approve or reject")
    check_sig(approval_id, d, sig)
    a = APPROVALS.get(approval_id)
    if not a:
        raise HTTPException(404, "Approval not found (server may have restarted)")
    if a["status"] != "pending":  # idempotent — second tap does nothing
        return a
    a["status"] = "approved" if d == "approve" else "rejected"
    a["decided_at"] = now_iso()
    a["history"].append({"at": a["decided_at"], "event": a["status"], "via": "ntfy"})
    action_type = (a.get("action") or {}).get("type")
    if a["status"] == "approved" and action_type in ON_APPROVE:
        try:
            a["action_result"] = await ON_APPROVE[action_type](a)
        except Exception as e:  # noqa: BLE001 — a failed side effect must not 500 the phone tap
            a["action_result"] = {"sent": False, "reason": type(e).__name__}
        a["history"].append({"at": now_iso(), "event": f"action:{action_type}", "result": a["action_result"]})
    if N8N_DECISION_WEBHOOK:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                await client.post(N8N_DECISION_WEBHOOK, json=a)
        except httpx.HTTPError:
            a["history"].append({"at": now_iso(), "event": "n8n_forward_failed"})
    return a


@app.get("/api/approvals/{approval_id}/decide", response_class=HTMLResponse)
async def decide_get(approval_id: str, d: str, sig: str):
    a = await apply_decision(approval_id, d, sig)
    ok = a["status"] == "approved"
    colour = "#3fb950" if ok else "#f85149"
    return f"""<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<title>Hercules</title><body style="background:#0b0b1a;color:#eee;font-family:system-ui;display:grid;place-items:center;height:100vh;margin:0">
<div style="text-align:center;padding:24px"><div style="font-size:64px">{'✅' if ok else '❌'}</div>
<h2 style="color:{colour};margin:8px 0">{a['status'].upper()}</h2><p>{a['title']}</p>
<p style="color:#888;font-size:13px">You can close this tab.</p></div></body>"""


@app.post("/api/approvals/{approval_id}/decide")
async def decide_post(approval_id: str, d: str, sig: str):
    return await apply_decision(approval_id, d, sig)


# ── Stripe sales + DIY onboarding (stripe_sales.py) ───────────────────────
app.include_router(stripe_sales.router)
stripe_sales.register(ON_APPROVE)


# ── Trading (OctoBot, read-only) ───────────────────────────────────────────
@app.get("/api/trading/snapshot", dependencies=[Depends(require_token)])
async def trading_snapshot(refresh: bool = False):
    """Bot status, open orders/positions, recent trades and paper P&L. Read-only, cached 60s."""
    return await OCTOBOT.snapshot(force=refresh)
