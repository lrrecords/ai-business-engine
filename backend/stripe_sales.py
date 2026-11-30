"""
Stripe sales → phone pings, and one-tap DIY portal invites.

POST /api/stripe/webhook   public — authenticated by the Stripe-Signature header only

What it does
  checkout.session.completed      → "💰 Sale" ntfy ping
    · paid through a DIY Payment Link (STRIPE_DIY_PAYMENT_LINKS) → also creates a Hercules
      approval "Send DIY portal invite to <email>?". Tapping YES sends the Supabase invite.
  customer.subscription.deleted   → "📉 Subscription cancelled" ping
  anything else                   → 200 {"ignored": true}

No Stripe API calls and no new dependencies: the signature check is stdlib HMAC-SHA256.
State (seen event ids) is in memory, like approvals — a redeploy forgets it.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from typing import Callable, Optional

import httpx
from fastapi import APIRouter, HTTPException, Request

router = APIRouter()

MAX_BODY_BYTES = 64 * 1024
SIGNATURE_TOLERANCE_SECONDS = 300

SEEN_EVENTS: dict[str, float] = {}
SEEN_LIMIT = 1000


# ── Config (read at call time so tests and Railway variable changes just work) ─
def cfg(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def diy_links() -> set[str]:
    return {x.strip() for x in cfg("STRIPE_DIY_PAYMENT_LINKS").split(",") if x.strip()}


def stripe_configured() -> bool:
    return bool(cfg("STRIPE_WEBHOOK_SECRET"))


def invite_configured() -> bool:
    return bool(cfg("SUPABASE_URL") and cfg("SUPABASE_SERVICE_ROLE_KEY"))


# ── Pure helpers ─────────────────────────────────────────────────────────────
def verify_stripe_signature(
    payload: bytes, header: Optional[str], secret: str, now: Optional[float] = None,
    tolerance: int = SIGNATURE_TOLERANCE_SECONDS,
) -> bool:
    """True if any v1 signature in the Stripe-Signature header matches. Never raises."""
    try:
        if not payload or not header or not secret:
            return False
        parts: dict[str, list[str]] = {}
        for item in header.split(","):
            if "=" not in item:
                continue
            k, v = item.split("=", 1)
            parts.setdefault(k.strip(), []).append(v.strip())
        t = parts.get("t", [None])[0]
        sigs = parts.get("v1", [])
        if not t or not sigs:
            return False
        ts = int(t)
        now = time.time() if now is None else now
        if abs(now - ts) > tolerance:
            return False
        expected = hmac.new(secret.encode(), f"{t}.".encode() + payload, hashlib.sha256).hexdigest()
        return any(hmac.compare_digest(expected, s) for s in sigs)
    except Exception:
        return False


def parse_sale(event: dict, diy: set[str]) -> Optional[dict]:
    """Turn a Stripe event into a small sale dict, or None if we don't care about it."""
    if not isinstance(event, dict):
        return None
    etype = event.get("type")
    obj = (event.get("data") or {}).get("object") or {}
    if not isinstance(obj, dict):
        obj = {}
    if etype == "checkout.session.completed":
        details = obj.get("customer_details") or {}
        email = (details.get("email") or obj.get("customer_email") or "").strip().lower()
        name = (details.get("name") or "").strip()
        amount = obj.get("amount_total")
        sale = {
            "kind": "diy" if obj.get("payment_link") in diy else "sale",
            "email": email,
            "name": name,
            "amount": (amount / 100) if isinstance(amount, (int, float)) else None,
            "currency": (obj.get("currency") or "aud").upper(),
            "session_id": obj.get("id") or "",
            "note": "",
        }
        if sale["kind"] == "diy" and not email:
            sale["kind"] = "sale"
            sale["note"] = "no email — invite manually"
        return sale
    if etype == "customer.subscription.deleted":
        return {"kind": "cancelled", "subscription_id": obj.get("id") or "", "customer": obj.get("customer") or ""}
    return None


def money(amount: Optional[float], currency: str) -> str:
    if amount is None:
        return "amount unknown"
    prefix = "A$" if currency == "AUD" else f"{currency} "
    return f"{prefix}{amount:,.2f}"


def build_sale_ping(sale: dict) -> dict:
    """ntfy JSON payload (without topic) for a sale or cancellation."""
    if sale["kind"] == "cancelled":
        return {
            "title": "📉 Subscription cancelled",
            "message": f"Subscription {sale.get('subscription_id') or '?'} was cancelled.",
            "priority": 3,
            "tags": ["chart_with_downwards_trend"],
        }
    who = sale.get("name") or sale.get("email") or "someone"
    title = f"💰 Sale: {who} — {money(sale.get('amount'), sale.get('currency', 'AUD'))}"
    if sale["kind"] == "diy":
        title += " DIY"
    msg = "New Stripe checkout."
    if sale["kind"] == "diy":
        msg = "Artist Page DIY signup. Approve the portal invite in Hercules."
    if sale.get("note"):
        msg += f" ({sale['note']})"
    ping = {"title": title[:250], "message": msg, "priority": 4, "tags": ["moneybag"]}
    if sale.get("session_id"):
        ping["actions"] = [{
            "action": "view",
            "label": "Open in Stripe",
            "url": f"https://dashboard.stripe.com/checkout/sessions/{sale['session_id']}",
        }]
    return ping


async def publish(ping: dict) -> dict:
    topic = cfg("NTFY_TOPIC")
    if not topic:
        return {"sent": False, "reason": "NTFY_TOPIC not set"}
    server = cfg("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
    token = cfg("NTFY_TOKEN")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(server, json={"topic": topic, **ping}, headers=headers)
        return {"sent": r.status_code == 200, "status": r.status_code}
    except Exception as e:  # never let a ping failure become a 500
        return {"sent": False, "reason": type(e).__name__}


async def send_portal_invite(action: dict) -> dict:
    """ON_APPROVE handler for action type 'diy_invite'. Never raises, never logs keys."""
    url, key = cfg("SUPABASE_URL").rstrip("/"), cfg("SUPABASE_SERVICE_ROLE_KEY")
    email = (action or {}).get("email") or ""
    if not (url and key):
        return {"sent": False, "reason": "Supabase invite not configured"}
    if not email:
        return {"sent": False, "reason": "no email on the approval"}
    body = {
        "email": email,
        "data": {"name": action.get("name") or "", "source": "stripe_diy"},
        "redirect_to": cfg(
            "PORTAL_INVITE_REDIRECT", "https://artists.lrrecords.com.au/admin/admin.html?label=lrrecords"
        ),
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(
                f"{url}/auth/v1/invite",
                json=body,
                headers={"apikey": key, "Authorization": f"Bearer {key}"},
            )
        if r.status_code in (200, 201):
            return {"sent": True}
        text = r.text.lower()
        if "already" in text and "regist" in text:
            return {"sent": False, "reason": "already registered"}
        return {"sent": False, "reason": f"supabase {r.status_code}"}
    except Exception as e:
        return {"sent": False, "reason": type(e).__name__}


def remember(event_id: str) -> bool:
    """True if this event id is new. Keeps the dict bounded."""
    if event_id in SEEN_EVENTS:
        return False
    if len(SEEN_EVENTS) >= SEEN_LIMIT:
        for k in sorted(SEEN_EVENTS, key=SEEN_EVENTS.get)[: SEEN_LIMIT // 10]:
            SEEN_EVENTS.pop(k, None)
    SEEN_EVENTS[event_id] = time.time()
    return True


# ── Route ───────────────────────────────────────────────────────────────────
# Set by hercules_os at import time: creates an approval through the same code path
# as POST /api/approvals and returns it.
CREATE_APPROVAL: Optional[Callable] = None


@router.post("/api/stripe/webhook")
async def stripe_webhook(request: Request):
    secret = cfg("STRIPE_WEBHOOK_SECRET")
    if not secret:
        raise HTTPException(503, "STRIPE_WEBHOOK_SECRET not set on the server")
    payload = await request.body()
    if len(payload) > MAX_BODY_BYTES:
        raise HTTPException(413, "Payload too large")
    if not verify_stripe_signature(payload, request.headers.get("stripe-signature"), secret):
        raise HTTPException(400, "Invalid Stripe signature")
    try:
        event = json.loads(payload)
    except ValueError:
        raise HTTPException(400, "Invalid JSON")
    if not isinstance(event, dict):
        raise HTTPException(400, "Invalid event")

    event_id = str(event.get("id") or "")
    if event_id and not remember(event_id):
        return {"ok": True, "duplicate": True}

    sale = parse_sale(event, diy_links())
    if sale is None:
        return {"ok": True, "ignored": True}

    result: dict = {"ok": True, "kind": sale["kind"], "ntfy": await publish(build_sale_ping(sale))}

    if sale["kind"] == "diy":
        if CREATE_APPROVAL is None:
            result["approval"] = {"created": False, "reason": "approvals not wired"}
        else:
            try:
                a = await CREATE_APPROVAL(
                    title=f"Send DIY portal invite to {sale['email']}?",
                    detail=f"{sale.get('name') or sale['email']} bought Artist Page DIY. "
                           "YES sends the artist-portal invite email from Supabase.",
                    risk="low",
                    source="stripe",
                    rollback="Delete the user in Supabase → Authentication → Users",
                    action={"type": "diy_invite", "email": sale["email"], "name": sale.get("name") or ""},
                )
                result["approval"] = {"created": True, "id": a["id"]}
            except Exception as e:
                result["approval"] = {"created": False, "reason": type(e).__name__}
    return result
