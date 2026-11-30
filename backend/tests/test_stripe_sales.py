"""Tests for Stripe sale pings + DIY portal invites. No network: ntfy and Supabase are stubbed."""

import hashlib
import hmac
import json
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ.setdefault("HERCULES_TOKEN", "test-token")
os.environ.setdefault("HMAC_SECRET", "test-hmac")

import hercules_os  # noqa: E402
import stripe_sales  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

SECRET = "whsec_test"
client = TestClient(hercules_os.app)


def signed_headers(payload: bytes, secret: str = SECRET, ts: int | None = None, extra_v1: str = "") -> dict:
    ts = int(time.time()) if ts is None else ts
    sig = hmac.new(secret.encode(), f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
    header = f"t={ts},v1={sig}" + (f",v1={extra_v1}" if extra_v1 else "")
    return {"stripe-signature": header, "content-type": "application/json"}


def checkout_event(eid="evt_1", link="plink_other", email="Fan@Example.com ", name="Jo Fan", amount=1200):
    return {
        "id": eid,
        "type": "checkout.session.completed",
        "data": {"object": {
            "id": "cs_test_123",
            "payment_link": link,
            "amount_total": amount,
            "currency": "aud",
            "customer_details": {"email": email, "name": name},
        }},
    }


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", SECRET)
    monkeypatch.setenv("STRIPE_DIY_PAYMENT_LINKS", "plink_monthly, plink_yearly")
    monkeypatch.setenv("NTFY_TOPIC", "test-topic")
    monkeypatch.setenv("SUPABASE_URL", "https://proj.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "service-key")
    stripe_sales.SEEN_EVENTS.clear()
    hercules_os.APPROVALS.clear()

    pings, invites = [], []

    async def fake_publish(ping):
        pings.append(ping)
        return {"sent": True}

    async def fake_push_ntfy(a):
        return {"sent": True}

    async def fake_invite(action):
        invites.append(action)
        return {"sent": True}

    monkeypatch.setattr(stripe_sales, "publish", fake_publish)
    monkeypatch.setattr(hercules_os, "push_ntfy", fake_push_ntfy)
    monkeypatch.setitem(hercules_os.ON_APPROVE, "diy_invite", fake_invite)
    return {"pings": pings, "invites": invites}


def post_event(event, **kw):
    payload = json.dumps(event).encode()
    return client.post("/api/stripe/webhook", content=payload, headers=signed_headers(payload, **kw))


# ── Signature ───────────────────────────────────────────────────────────────
def test_signature_valid_invalid_stale_multi():
    p = b'{"a":1}'
    now = 1_800_000_000
    good = hmac.new(SECRET.encode(), f"{now}.".encode() + p, hashlib.sha256).hexdigest()
    assert stripe_sales.verify_stripe_signature(p, f"t={now},v1={good}", SECRET, now=now)
    assert not stripe_sales.verify_stripe_signature(p, f"t={now},v1={'0' * 64}", SECRET, now=now)
    assert not stripe_sales.verify_stripe_signature(p, f"t={now},v1={good}", SECRET, now=now + 301)
    assert stripe_sales.verify_stripe_signature(p, f"t={now},v1={'0' * 64},v1={good}", SECRET, now=now)
    assert not stripe_sales.verify_stripe_signature(p, None, SECRET)
    assert not stripe_sales.verify_stripe_signature(p, "garbage", SECRET)
    assert not stripe_sales.verify_stripe_signature(p, "t=notanumber,v1=abc", SECRET)


# ── parse_sale ──────────────────────────────────────────────────────────────
def test_parse_sale_cases():
    diy = {"plink_monthly"}
    s = stripe_sales.parse_sale(checkout_event(link="plink_monthly"), diy)
    assert s["kind"] == "diy" and s["email"] == "fan@example.com" and s["amount"] == 12.0 and s["currency"] == "AUD"
    assert stripe_sales.parse_sale(checkout_event(link="plink_other"), diy)["kind"] == "sale"
    no_email = stripe_sales.parse_sale(checkout_event(link="plink_monthly", email=""), diy)
    assert no_email["kind"] == "sale" and "invite manually" in no_email["note"]
    assert stripe_sales.parse_sale({"type": "customer.subscription.deleted", "data": {"object": {"id": "sub_1"}}}, diy)["kind"] == "cancelled"
    assert stripe_sales.parse_sale({"type": "invoice.paid"}, diy) is None
    assert stripe_sales.parse_sale({"type": "checkout.session.completed"}, diy)["amount"] is None
    assert stripe_sales.parse_sale("nope", diy) is None


# ── Webhook route ───────────────────────────────────────────────────────────
def test_bad_signature_400():
    payload = json.dumps(checkout_event()).encode()
    r = client.post("/api/stripe/webhook", content=payload, headers=signed_headers(payload, secret="wrong"))
    assert r.status_code == 400


def test_too_large_413():
    payload = b"x" * (64 * 1024 + 1)
    r = client.post("/api/stripe/webhook", content=payload, headers=signed_headers(payload))
    assert r.status_code == 413


def test_not_configured_503(monkeypatch):
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "")
    assert post_event(checkout_event()).status_code == 503


def test_ignored_event(env):
    r = post_event({"id": "evt_x", "type": "invoice.paid", "data": {"object": {}}})
    assert r.status_code == 200 and r.json()["ignored"] is True
    assert env["pings"] == []


def test_plain_sale_pings_no_approval(env):
    r = post_event(checkout_event())
    assert r.status_code == 200 and r.json()["kind"] == "sale"
    assert len(env["pings"]) == 1 and env["pings"][0]["title"] == "💰 Sale: Jo Fan — A$12.00"
    assert hercules_os.APPROVALS == {}


def test_duplicate_event(env):
    post_event(checkout_event(eid="evt_dup"))
    r = post_event(checkout_event(eid="evt_dup"))
    assert r.json() == {"ok": True, "duplicate": True}
    assert len(env["pings"]) == 1


def test_diy_creates_one_approval_and_approve_invites_once(env):
    r = post_event(checkout_event(link="plink_yearly"))
    body = r.json()
    assert body["kind"] == "diy" and body["approval"]["created"] is True
    assert len(env["pings"]) == 1 and env["pings"][0]["title"].endswith("DIY")
    assert len(hercules_os.APPROVALS) == 1
    aid = body["approval"]["id"]
    a = hercules_os.APPROVALS[aid]
    assert a["action"] == {"type": "diy_invite", "email": "fan@example.com", "name": "Jo Fan"}

    sig = hercules_os.sign(aid, "approve")
    assert client.get(f"/api/approvals/{aid}/decide?d=approve&sig={sig}").status_code == 200
    assert len(env["invites"]) == 1
    client.get(f"/api/approvals/{aid}/decide?d=approve&sig={sig}")  # second tap
    assert len(env["invites"]) == 1
    assert hercules_os.APPROVALS[aid]["action_result"] == {"sent": True}


def test_reject_sends_no_invite(env):
    aid = post_event(checkout_event(eid="evt_r", link="plink_monthly")).json()["approval"]["id"]
    sig = hercules_os.sign(aid, "reject")
    client.get(f"/api/approvals/{aid}/decide?d=reject&sig={sig}")
    assert env["invites"] == []


def test_public_api_cannot_inject_action(env):
    r = client.post(
        "/api/approvals",
        json={"title": "hack", "action": {"type": "diy_invite", "email": "evil@example.com"}},
        headers={"X-Hercules-Token": os.environ["HERCULES_TOKEN"]},
    )
    assert r.status_code == 200 and "action" not in r.json()
    aid = r.json()["id"]
    sig = hercules_os.sign(aid, "approve")
    client.get(f"/api/approvals/{aid}/decide?d=approve&sig={sig}")
    assert env["invites"] == []


def test_decide_page_escapes_title(env):
    aid = post_event(checkout_event(eid="evt_x2", link="plink_monthly", email="<script>@x.com")).json()["approval"]["id"]
    sig = hercules_os.sign(aid, "reject")
    page = client.get(f"/api/approvals/{aid}/decide?d=reject&sig={sig}").text
    assert "<script>" not in page


def test_health_flags():
    integ = client.get("/health").json()["integrations"]
    assert integ["stripe_webhook"] is True and integ["supabase_invite"] is True


# ── send_portal_invite (real function, stubbed httpx) ──────────────────────
class FakeResp:
    def __init__(self, code, text=""):
        self.status_code, self.text = code, text


class FakeClient:
    calls = []
    resp = FakeResp(200)

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def post(self, url, json=None, headers=None):
        FakeClient.calls.append((url, json, headers))
        return FakeClient.resp


@pytest.mark.anyio
async def test_send_portal_invite(monkeypatch):
    monkeypatch.setattr(stripe_sales.httpx, "AsyncClient", FakeClient)
    FakeClient.calls.clear()
    FakeClient.resp = FakeResp(200)
    assert await stripe_sales.send_portal_invite({"email": "a@b.com", "name": "A"}) == {"sent": True}
    url, body, headers = FakeClient.calls[0]
    assert url == "https://proj.supabase.co/auth/v1/invite" and body["data"]["source"] == "stripe_diy"

    FakeClient.resp = FakeResp(422, "User already registered")
    assert (await stripe_sales.send_portal_invite({"email": "a@b.com"}))["reason"] == "already registered"

    monkeypatch.setenv("SUPABASE_URL", "")
    FakeClient.calls.clear()
    assert (await stripe_sales.send_portal_invite({"email": "a@b.com"}))["sent"] is False
    assert FakeClient.calls == []


@pytest.fixture
def anyio_backend():
    return "asyncio"
