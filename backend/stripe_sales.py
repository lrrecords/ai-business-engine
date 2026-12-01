"""
Stripe sales + DIY artist-portal onboarding for Hercules OS.

  POST /api/stripe/webhook   public — auth is the Stripe-Signature header only

Flow
  Stripe Payment Link sale → signed webhook → ntfy "💰 Sale" ping to Brett.
  If the sale came from an Artist Page DIY Payment Link (STRIPE_DIY_PAYMENT_LINKS),
  an approval card is also created. Only when Brett taps YES does Hercules send the
  buyer a Supabase Auth invite to the artist portal. Nothing is emailed before YES.

No Stripe or Supabase SDK: stdlib hmac for the signature, httpx for HTTP.
Config shared with the rest of Hercules (NTFY_*, approvals) is read from
hercules_os at call time; only the Stripe/Supabase variables are read here.
Never logs keys, signatures or payloads.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import time
from typing import Any, Optional

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

# ── Config (Stripe / Supabase only; everything else comes from hercules_os) ──
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
STRIPE_DIY_PAYMENT_LINKS = {
    p.strip() for p in os.getenv("STRIPE_DIY_PAYMENT_LINKS", "").split(",") if p.strip()
}
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
PORTAL_INVITE_REDIRECT = os.getenv(
    "PORTAL_INVITE_REDIRECT",
    "https://artists.lrrecords.com.au/admin/admin.html?label=lrrecords",
)

MAX_BODY_BYTES = 64 * 1024
SIGNATURE_TOLERANCE = 300
SEEN_EVENTS_MAX = 2000
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# event.id → first-seen unix time. In-memory, like APPROVALS: lost on redeploy.
SEEN_EVENTS: dict[str, float] = {}

router = APIRouter()


def _hos():
    """hercules_os, imported lazily so this module has no import-time cycle."""
    import hercules_os

    return hercules_os


def supabase_cfg() -> dict:
    return {
        "SUPABASE_URL": SUPABASE_URL,
        "SUPABASE_SERVICE_ROLE_KEY": SUPABASE_SERVICE_ROLE_KEY,
        "PORTAL_INVITE_REDIRECT": PORTAL_INVITE_REDIRECT,
    }


# ── Pure helpers ───────────────────────────────────────────────────────────
def verify_stripe_signature(
    payload: bytes, header: str, secret: str, now: int, tolerance: int = SIGNATURE_TOLERANCE
) -> bool:
    """Stripe webhook signature check (scheme v1). Never raises."""
    try:
        if not secret or not header or not isinstance(payload, (bytes, bytearray)):
            return False
        ts: Optional[str] = None
        sigs: list[str] = []
        for part in header.split(","):
            key, sep, value = part.strip().partition("=")
            if not sep:
                continue
            if key == "t":
                ts = value
            elif key == "v1" and value:
                sigs.append(value)
        if not ts or not sigs:
            return False
        t = int(ts)
        if abs(int(now) - t) > tolerance:
            return False
        expected = hmac.new(secret.encode(), ts.encode() + b"." + bytes(payload), hashlib.sha256).hexdigest()
        # compare against every v1 (Stripe sends several during secret rotation)
        return any(hmac.compare_digest(expected, s) for s in sigs)
    except Exception:  # noqa: BLE001 — must never raise on hostile input
        return False


def _d(v: Any) -> dict:
    return v if isinstance(v, dict) else {}


def _s(v: Any) -> str:
    return v.strip() if isinstance(v, str) else ""


def parse_sale(event: dict, diy_links: set[str]) -> Optional[dict]:
    """Turn a Stripe event into a small sale dict, or None if we don't care about it."""
    event = _d(event)
    etype = event.get("type")
    obj = _d(_d(event.get("data")).get("object"))

    if etype == "checkout.session.completed":
        cd = _d(obj.get("customer_details"))
        email = _s(cd.get("email")).lower()
        amount_total = obj.get("amount_total")
        amount = amount_total / 100 if isinstance(amount_total, (int, float)) and not isinstance(amount_total, bool) else 0.0
        payment_link = _s(obj.get("payment_link"))
        kind = "diy" if payment_link and payment_link in diy_links else "sale"
        note = ""
        if kind == "diy" and not EMAIL_RE.match(email):
            kind, note = "sale", "no email — invite manually"
        return {
            "kind": kind,
            "email": email,
            "name": _s(cd.get("name")),
            "amount": amount,
            "currency": _s(obj.get("currency")).upper(),
            "mode": _s(obj.get("mode")),
            "payment_link": payment_link,
            "session_id": _s(obj.get("id")),
            "note": note,
        }

    if etype == "customer.subscription.deleted":
        return {
            "kind": "cancelled",
            "subscription_id": _s(obj.get("id")),
            "customer": _s(obj.get("customer")),
        }

    return None


def _money(amount: float, currency: str) -> str:
    if currency in ("AUD", ""):
        return f"A${amount:.2f}"
    return f"{currency} {amount:.2f}"


def build_sale_ping(sale: dict) -> dict:
    """ntfy JSON-publish payload (without topic) for a parsed sale."""
    if sale.get("kind") == "cancelled":
        sub = sale.get("subscription_id") or ""
        payload = {
            "title": "📉 Subscription cancelled",
            "message": f"Subscription: {sub or '?'}\nCustomer: {sale.get('customer') or '?'}",
            "priority": 3,
            "tags": ["chart_with_downwards_trend"],
        }
        if sub:
            payload["actions"] = [
                {"action": "view", "label": "Open in Stripe", "url": f"https://dashboard.stripe.com/subscriptions/{sub}"}
            ]
        return payload

    who = sale.get("name") or sale.get("email") or "unknown buyer"
    title = f"💰 Sale: {who} — {_money(float(sale.get('amount') or 0), sale.get('currency') or '')}"
    if sale.get("kind") == "diy":
        title += " · DIY"
    lines = [
        f"Email: {sale.get('email') or '—'}",
        f"Mode: {sale.get('mode') or '—'}",
        f"Payment link: {sale.get('payment_link') or '—'}",
    ]
    if sale.get("kind") == "diy":
        lines.append("Approval card sent — tap YES to invite them to the artist portal.")
    if sale.get("note"):
        lines.append(f"Note: {sale['note']}")
    payload = {
        "title": title[:250],
        "message": "\n".join(lines),
        "priority": 4,
        "tags": ["moneybag"],
    }
    if sale.get("session_id"):
        payload["actions"] = [
            {
                "action": "view",
                "label": "Open in Stripe",
                "url": f"https://dashboard.stripe.com/checkout/sessions/{sale['session_id']}",
            }
        ]
    return payload


# ── Side effects ───────────────────────────────────────────────────────────
async def publish_ntfy(payload: dict) -> dict:
    """Same JSON-publish pattern as hercules_os.push_ntfy, using its NTFY_* config."""
    hos = _hos()
    if not hos.NTFY_TOPIC:
        return {"sent": False, "reason": "NTFY_TOPIC not set"}
    headers = {"Authorization": f"Bearer {hos.NTFY_TOKEN}"} if hos.NTFY_TOKEN else {}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(hos.NTFY_SERVER, json={"topic": hos.NTFY_TOPIC, **payload}, headers=headers)
        return {"sent": r.status_code == 200, "status": r.status_code}
    except httpx.HTTPError as e:
        return {"sent": False, "reason": type(e).__name__}


async def send_portal_invite(email: str, name: str, cfg: dict, client: Optional[httpx.AsyncClient]) -> dict:
    """Supabase Auth admin invite. Never raises, never logs the key."""
    url = (cfg.get("SUPABASE_URL") or "").rstrip("/")
    key = cfg.get("SUPABASE_SERVICE_ROLE_KEY") or ""
    redirect = cfg.get("PORTAL_INVITE_REDIRECT") or ""
    if not url or not key:
        return {"sent": False, "reason": "SUPABASE_* not set"}
    if not EMAIL_RE.match(email or ""):
        return {"sent": False, "reason": "invalid email"}
    body = {"email": email, "data": {"name": name or "", "source": "stripe_diy"}}
    params = {}
    if redirect:
        # GoTrue reads redirect_to from the query string; also sent in the body as briefed.
        body["redirect_to"] = redirect
        params["redirect_to"] = redirect
    headers = {"apikey": key, "Authorization": f"Bearer {key}"}
    try:
        if client is None:
            async with httpx.AsyncClient(timeout=10) as c:
                r = await c.post(f"{url}/auth/v1/invite", json=body, params=params, headers=headers)
        else:
            r = await client.post(f"{url}/auth/v1/invite", json=body, params=params, headers=headers)
    except Exception as e:  # noqa: BLE001
        return {"sent": False, "reason": type(e).__name__}
    if r.status_code in (200, 201):
        return {"sent": True, "status": r.status_code}
    if r.status_code in (400, 422) and "already" in (r.text or "").lower():
        return {"sent": False, "status": r.status_code, "reason": "already registered"}
    return {"sent": False, "status": r.status_code, "reason": f"supabase error {r.status_code}"}


async def diy_invite_handler(a: dict) -> dict:
    """ON_APPROVE handler for action type "diy_invite"."""
    action = a.get("action") or {}
    return await send_portal_invite(action.get("email", ""), action.get("name", ""), supabase_cfg(), None)


def register(on_approve: dict) -> None:
    on_approve["diy_invite"] = diy_invite_handler


def _remember(event_id: str) -> None:
    SEEN_EVENTS[event_id] = time.time()
    if len(SEEN_EVENTS) > SEEN_EVENTS_MAX:
        for old in sorted(SEEN_EVENTS, key=SEEN_EVENTS.get)[: len(SEEN_EVENTS) - SEEN_EVENTS_MAX]:
            SEEN_EVENTS.pop(old, None)


# ── Webhook ────────────────────────────────────────────────────────────────
@router.post("/api/stripe/webhook")
async def stripe_webhook(request: Request):
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > MAX_BODY_BYTES:
        return JSONResponse({"ok": False, "error": "payload too large"}, status_code=413)
    payload = await request.body()
    if len(payload) > MAX_BODY_BYTES:
        return JSONResponse({"ok": False, "error": "payload too large"}, status_code=413)

    sig_header = request.headers.get("stripe-signature", "")
    if not verify_stripe_signature(payload, sig_header, STRIPE_WEBHOOK_SECRET, int(time.time())):
        return JSONResponse({"ok": False, "error": "bad signature"}, status_code=400)

    try:
        event = json.loads(payload)
    except ValueError:
        return JSONResponse({"ok": False, "error": "invalid json"}, status_code=400)
    if not isinstance(event, dict):
        return JSONResponse({"ok": False, "error": "invalid json"}, status_code=400)

    event_id = event.get("id") if isinstance(event.get("id"), str) else ""
    if event_id:
        if event_id in SEEN_EVENTS:
            return {"ok": True, "duplicate": True}
        _remember(event_id)  # before any await, so a concurrent retry is also caught

    sale = parse_sale(event, STRIPE_DIY_PAYMENT_LINKS)
    if sale is None:
        return {"ok": True, "ignored": True}

    out: dict[str, Any] = {"ok": True, "kind": sale["kind"]}
    try:
        out["ntfy"] = await publish_ntfy(build_sale_ping(sale))
    except Exception as e:  # noqa: BLE001 — Stripe must always get a 2xx
        out["ntfy"] = {"sent": False, "reason": type(e).__name__}

    if sale["kind"] == "diy":
        try:
            hos = _hos()
            who = sale["name"] or sale["email"]
            detail = (
                f"Name: {sale['name'] or '—'}\n"
                f"Email: {sale['email']}\n"
                f"Amount: {_money(sale['amount'], sale['currency'])}\n"
                f"Plan: {sale['payment_link']} ({sale['mode'] or '?'})\n\n"
                f"YES sends {who} a Supabase invite to the artist portal."
            )
            a = await hos.create_approval_record(
                {
                    "title": f"Send DIY portal invite to {sale['email']}?"[:200],
                    "detail": detail[:2000],
                    "risk": "low",
                    "source": "stripe",
                    "rollback": "Delete the user in Supabase → Auth → Users",
                },
                action={"type": "diy_invite", "email": sale["email"], "name": sale["name"]},
            )
            out["approval_id"] = a["id"]
            out["approval_ntfy"] = a.get("ntfy")
        except Exception as e:  # noqa: BLE001
            out["approval_error"] = type(e).__name__
    return out
