"""Tests for the Stripe sales webhook + DIY portal-invite approval flow. No network."""

from __future__ import annotations

import hashlib
import hmac
import json
import time

import httpx
import pytest
from fastapi.testclient import TestClient

import hercules_os as hos
import stripe_sales as ss

WHSEC = "whsec_test_secret"
TOKEN = "test-token"
REDIRECT = "https://artists.lrrecords.com.au/admin/admin.html?label=lrrecords"


# ── helpers ────────────────────────────────────────────────────────────────
def sig_header(payload: bytes, secret: str = WHSEC, t: int | None = None) -> str:
    t = int(time.time()) if t is None else t
    v1 = hmac.new(secret.encode(), f"{t}.".encode() + payload, hashlib.sha256).hexdigest()
    return f"t={t},v1={v1}"


def checkout_event(eid="evt_1", link="plink_monthly", email=" Artist@Example.COM ", name="Ada Artist",
                   amount=1200, currency="aud", **extra):
    obj = {
        "id": "cs_test_123",
        "object": "checkout.session",
        "amount_total": amount,
        "currency": currency,
        "mode": "subscription",
        "payment_link": link,
        "customer_details": {"email": email, "name": name},
    }
    obj.update(extra)
    return {"id": eid, "type": "checkout.session.completed", "data": {"object": obj}}


@pytest.fixture
def env(monkeypatch):
    """Configured server with ntfy + Supabase stubbed out."""
    monkeypatch.setattr(hos, "HERCULES_TOKEN", TOKEN)
    monkeypatch.setattr(hos, "HMAC_SECRET", "hmac-test")
    monkeypatch.setattr(hos, "PUBLIC_URL", "http://testserver")
    monkeypatch.setattr(hos, "N8N_DECISION_WEBHOOK", "")
    monkeypatch.setattr(hos, "APPROVALS", {})
    monkeypatch.setattr(ss, "SEEN_EVENTS", {})
    monkeypatch.setattr(ss, "STRIPE_WEBHOOK_SECRET", WHSEC)
    monkeypatch.setattr(ss, "STRIPE_DIY_PAYMENT_LINKS", {"plink_monthly", "plink_yearly"})
    monkeypatch.setattr(ss, "SUPABASE_URL", "https://proj.supabase.co")
    monkeypatch.setattr(ss, "SUPABASE_SERVICE_ROLE_KEY", "service-role-test")
    monkeypatch.setattr(ss, "PORTAL_INVITE_REDIRECT", REDIRECT)

    calls = {"pings": [], "approval_pushes": [], "invites": []}

    async def fake_publish(payload):
        calls["pings"].append(payload)
        return {"sent": True, "status": 200}

    async def fake_push(a):
        calls["approval_pushes"].append(a["id"])
        return {"sent": True, "status": 200}

    calls["invite_result"] = {"sent": True, "status": 200}

    async def fake_invite(email, name, cfg, client):
        calls["invites"].append({"email": email, "name": name, "cfg": cfg})
        return calls["invite_result"]

    monkeypatch.setattr(ss, "publish_ntfy", fake_publish)
    monkeypatch.setattr(hos, "push_ntfy", fake_push)
    monkeypatch.setattr(ss, "send_portal_invite", fake_invite)
    return calls


@pytest.fixture
def client(env):
    return TestClient(hos.app)


def post_event(client, event: dict, secret: str = WHSEC):
    body = json.dumps(event).encode()
    return client.post("/api/stripe/webhook", content=body,
                       headers={"Stripe-Signature": sig_header(body, secret), "Content-Type": "application/json"})


def tap(client, approval_id: str, decision: str):
    path = hos.decide_url(approval_id, decision).replace(hos.PUBLIC_URL, "")
    return client.get(path)


# ── verify_stripe_signature ────────────────────────────────────────────────
class TestVerify:
    body = b'{"id":"evt_1"}'
    now = 1_700_000_000

    def test_valid(self):
        assert ss.verify_stripe_signature(self.body, sig_header(self.body, t=self.now), WHSEC, self.now)

    def test_wrong_secret(self):
        assert not ss.verify_stripe_signature(self.body, sig_header(self.body, "whsec_other", self.now), WHSEC, self.now)

    def test_tampered_body(self):
        h = sig_header(self.body, t=self.now)
        assert not ss.verify_stripe_signature(b'{"id":"evt_2"}', h, WHSEC, self.now)

    @pytest.mark.parametrize("delta", [301, -301, 10_000])
    def test_outside_tolerance(self, delta):
        h = sig_header(self.body, t=self.now - delta)
        assert not ss.verify_stripe_signature(self.body, h, WHSEC, self.now)

    def test_inside_tolerance(self):
        h = sig_header(self.body, t=self.now - 299)
        assert ss.verify_stripe_signature(self.body, h, WHSEC, self.now)

    def test_missing_v1(self):
        assert not ss.verify_stripe_signature(self.body, f"t={self.now}", WHSEC, self.now)

    def test_missing_t(self):
        v1 = sig_header(self.body, t=self.now).split(",")[1]
        assert not ss.verify_stripe_signature(self.body, v1, WHSEC, self.now)

    def test_empty_secret(self):
        assert not ss.verify_stripe_signature(self.body, sig_header(self.body, "", self.now), "", self.now)

    @pytest.mark.parametrize("header", ["", "garbage", "t=abc,v1=xyz", ",,,", "t=,v1=", "=,=", None])
    def test_garbage_header(self, header):
        assert not ss.verify_stripe_signature(self.body, header, WHSEC, self.now)

    def test_multiple_v1_one_valid(self):
        good = sig_header(self.body, t=self.now).split(",")[1]
        h = f"t={self.now},v1={'0' * 64},{good},v0=deadbeef"
        assert ss.verify_stripe_signature(self.body, h, WHSEC, self.now)


# ── parse_sale ─────────────────────────────────────────────────────────────
DIY = {"plink_monthly", "plink_yearly"}


class TestParseSale:
    def test_diy_link(self):
        s = ss.parse_sale(checkout_event(), DIY)
        assert s["kind"] == "diy"
        assert s["email"] == "artist@example.com"
        assert s["name"] == "Ada Artist"
        assert s["amount"] == 12.0
        assert s["currency"] == "AUD"
        assert s["mode"] == "subscription"
        assert s["payment_link"] == "plink_monthly"
        assert s["session_id"] == "cs_test_123"

    def test_other_link_is_sale(self):
        assert ss.parse_sale(checkout_event(link="plink_merch"), DIY)["kind"] == "sale"

    def test_no_link_is_sale(self):
        assert ss.parse_sale(checkout_event(link=None), DIY)["kind"] == "sale"

    def test_non_aud(self):
        s = ss.parse_sale(checkout_event(currency="usd", amount=999), DIY)
        assert s["currency"] == "USD" and s["amount"] == 9.99

    def test_missing_customer_details(self):
        ev = checkout_event()
        del ev["data"]["object"]["customer_details"]
        s = ss.parse_sale(ev, DIY)
        assert s["kind"] == "sale"  # DIY without an email is downgraded
        assert s["email"] == "" and s["name"] == ""
        assert "invite manually" in s["note"]

    def test_odd_fields(self):
        ev = checkout_event()
        ev["data"]["object"].update(customer_details="nope", amount_total="12", currency=None, mode=5)
        s = ss.parse_sale(ev, DIY)
        assert s["amount"] == 0.0 and s["currency"] == "" and s["mode"] == ""

    @pytest.mark.parametrize("ev", [{}, {"type": "checkout.session.completed"},
                                    {"type": "checkout.session.completed", "data": "x"}, "not a dict", None])
    def test_garbage_events_never_raise(self, ev):
        ss.parse_sale(ev, DIY)

    def test_subscription_deleted(self):
        ev = {"id": "evt_9", "type": "customer.subscription.deleted",
              "data": {"object": {"id": "sub_1", "customer": "cus_1"}}}
        assert ss.parse_sale(ev, DIY) == {"kind": "cancelled", "subscription_id": "sub_1", "customer": "cus_1"}

    def test_invoice_paid_ignored(self):
        assert ss.parse_sale({"id": "evt_2", "type": "invoice.paid", "data": {"object": {}}}, DIY) is None


# ── build_sale_ping ────────────────────────────────────────────────────────
class TestPing:
    def test_aud_format_and_action(self):
        p = ss.build_sale_ping(ss.parse_sale(checkout_event(link="plink_merch"), DIY))
        assert p["title"] == "💰 Sale: Ada Artist — A$12.00"
        assert p["priority"] == 4 and p["tags"] == ["moneybag"]
        assert p["actions"][0]["action"] == "view"
        assert p["actions"][0]["url"] == "https://dashboard.stripe.com/checkout/sessions/cs_test_123"

    def test_diy_marked(self):
        p = ss.build_sale_ping(ss.parse_sale(checkout_event(), DIY))
        assert "A$12.00" in p["title"] and "DIY" in p["title"]

    def test_non_aud(self):
        p = ss.build_sale_ping(ss.parse_sale(checkout_event(currency="usd"), DIY))
        assert "USD 12.00" in p["title"] and "A$" not in p["title"]

    def test_email_when_no_name(self):
        p = ss.build_sale_ping(ss.parse_sale(checkout_event(name=None), DIY))
        assert p["title"].startswith("💰 Sale: artist@example.com")

    def test_title_trimmed(self):
        p = ss.build_sale_ping(ss.parse_sale(checkout_event(name="x" * 600), DIY))
        assert len(p["title"]) == 250

    def test_cancelled(self):
        p = ss.build_sale_ping({"kind": "cancelled", "subscription_id": "sub_1", "customer": "cus_1"})
        assert p["title"] == "📉 Subscription cancelled"
        assert p["priority"] == 3 and p["tags"] == ["chart_with_downwards_trend"]


# ── webhook ────────────────────────────────────────────────────────────────
class TestWebhook:
    def test_bad_signature(self, client, env):
        r = post_event(client, checkout_event(), secret="whsec_wrong")
        assert r.status_code == 400
        assert env["pings"] == [] and hos.APPROVALS == {}

    def test_no_signature(self, client, env):
        r = client.post("/api/stripe/webhook", content=b"{}")
        assert r.status_code == 400

    def test_unset_secret_rejects(self, client, env, monkeypatch):
        monkeypatch.setattr(ss, "STRIPE_WEBHOOK_SECRET", "")
        assert post_event(client, checkout_event(), secret="").status_code == 400

    def test_too_large(self, client, env):
        body = b'{"pad":"' + b"x" * (70 * 1024) + b'"}'
        r = client.post("/api/stripe/webhook", content=body, headers={"Stripe-Signature": sig_header(body)})
        assert r.status_code == 413
        assert env["pings"] == []

    def test_signed_non_json(self, client, env):
        body = b"not json"
        r = client.post("/api/stripe/webhook", content=body, headers={"Stripe-Signature": sig_header(body)})
        assert r.status_code == 400

    def test_unknown_event_ignored(self, client, env):
        r = post_event(client, {"id": "evt_x", "type": "invoice.paid", "data": {"object": {}}})
        assert r.status_code == 200 and r.json() == {"ok": True, "ignored": True}
        assert env["pings"] == []

    def test_duplicate(self, client, env):
        ev = checkout_event(eid="evt_dup", link="plink_merch")
        assert post_event(client, ev).json()["ok"] is True
        r = post_event(client, ev)
        assert r.status_code == 200 and r.json() == {"ok": True, "duplicate": True}
        assert len(env["pings"]) == 1

    def test_duplicate_diy_one_card(self, client, env):
        ev = checkout_event(eid="evt_dup_diy")
        post_event(client, ev)
        post_event(client, ev)
        assert len(env["pings"]) == 1 and len(hos.APPROVALS) == 1

    def test_diy_sale(self, client, env):
        r = post_event(client, checkout_event())
        assert r.status_code == 200
        j = r.json()
        assert j["kind"] == "diy" and j["ntfy"]["sent"] is True
        assert len(env["pings"]) == 1 and env["pings"][0]["title"].startswith("💰 Sale: Ada Artist")
        assert list(hos.APPROVALS) == [j["approval_id"]]
        a = hos.APPROVALS[j["approval_id"]]
        assert a["action"] == {"type": "diy_invite", "email": "artist@example.com", "name": "Ada Artist"}
        assert a["title"] == "Send DIY portal invite to artist@example.com?"
        assert a["risk"] == "low" and a["source"] == "stripe"
        assert a["rollback"] == "Delete the user in Supabase → Auth → Users"
        assert "plink_monthly" in a["detail"] and "A$12.00" in a["detail"]
        assert env["approval_pushes"] == [a["id"]]
        assert env["invites"] == []  # nothing sent to the customer before YES

    def test_ordinary_sale_no_approval(self, client, env):
        r = post_event(client, checkout_event(link="plink_merch"))
        assert r.json()["kind"] == "sale"
        assert len(env["pings"]) == 1 and hos.APPROVALS == {}

    def test_cancelled(self, client, env):
        ev = {"id": "evt_c", "type": "customer.subscription.deleted", "data": {"object": {"id": "sub_1"}}}
        assert post_event(client, ev).json()["kind"] == "cancelled"
        assert env["pings"][0]["title"] == "📉 Subscription cancelled" and hos.APPROVALS == {}

    def test_ntfy_failure_still_200(self, client, env, monkeypatch):
        async def boom(payload):
            raise RuntimeError("ntfy down")
        monkeypatch.setattr(ss, "publish_ntfy", boom)
        r = post_event(client, checkout_event())
        assert r.status_code == 200 and r.json()["ntfy"]["sent"] is False
        assert len(hos.APPROVALS) == 1

    def test_approval_failure_still_200(self, client, env, monkeypatch):
        async def boom(fields, action=None):
            raise RuntimeError("nope")
        monkeypatch.setattr(hos, "create_approval_record", boom)
        r = post_event(client, checkout_event())
        assert r.status_code == 200 and r.json()["approval_error"] == "RuntimeError"


# ── decision flow ──────────────────────────────────────────────────────────
class TestDecision:
    def _diy(self, client):
        return post_event(client, checkout_event()).json()["approval_id"]

    def test_approve_sends_invite_once(self, client, env):
        aid = self._diy(client)
        assert tap(client, aid, "approve").status_code == 200
        assert len(env["invites"]) == 1
        inv = env["invites"][0]
        assert inv["email"] == "artist@example.com" and inv["name"] == "Ada Artist"
        assert inv["cfg"]["PORTAL_INVITE_REDIRECT"] == REDIRECT
        a = hos.APPROVALS[aid]
        assert a["status"] == "approved" and a["action_result"] == {"sent": True, "status": 200}
        assert a["history"][-1]["event"] == "action:diy_invite"
        # second tap: idempotent, no second invite
        assert tap(client, aid, "approve").status_code == 200
        assert len(env["invites"]) == 1

    def test_reject_sends_nothing(self, client, env):
        aid = self._diy(client)
        tap(client, aid, "reject")
        assert hos.APPROVALS[aid]["status"] == "rejected"
        tap(client, aid, "approve")  # late YES after NO does nothing
        assert env["invites"] == [] and "action_result" not in hos.APPROVALS[aid]

    def test_bad_sig_sends_nothing(self, client, env):
        aid = self._diy(client)
        assert client.get(f"/api/approvals/{aid}/decide?d=approve&sig=bad").status_code == 403
        assert env["invites"] == []

    def test_already_registered(self, client, env):
        env["invite_result"] = {"sent": False, "status": 422, "reason": "already registered"}
        aid = self._diy(client)
        r = client.post(hos.decide_url(aid, "approve").replace(hos.PUBLIC_URL, ""))
        assert r.status_code == 200
        assert r.json()["status"] == "approved"
        assert r.json()["action_result"]["reason"] == "already registered"

    def test_handler_exception_does_not_500(self, client, env, monkeypatch):
        async def boom(*a, **k):
            raise RuntimeError("x")
        monkeypatch.setattr(ss, "send_portal_invite", boom)
        aid = self._diy(client)
        assert tap(client, aid, "approve").status_code == 200
        assert hos.APPROVALS[aid]["action_result"]["sent"] is False

    def test_plain_approval_runs_no_action(self, client, env):
        r = client.post("/api/approvals", json={"title": "Normal"}, headers={"X-Hercules-Token": TOKEN})
        aid = r.json()["id"]
        tap(client, aid, "approve")
        assert env["invites"] == [] and "action_result" not in hos.APPROVALS[aid]


def test_public_api_cannot_inject_action(client, env):
    body = {"title": "Sneaky", "action": {"type": "diy_invite", "email": "x@evil.com", "name": "x"}}
    r = client.post("/api/approvals", json=body, headers={"X-Hercules-Token": TOKEN})
    assert r.status_code == 200
    aid = r.json()["id"]
    assert "action" not in r.json() and "action" not in hos.APPROVALS[aid]
    tap(client, aid, "approve")
    assert env["invites"] == []


def test_decide_page_escapes_title(client, env):
    r = client.post(
        "/api/approvals",
        json={"title": "<script>alert(1)</script>"},
        headers={"X-Hercules-Token": TOKEN},
    )
    aid = r.json()["id"]
    page = tap(client, aid, "reject").text
    assert "<script>" not in page
    assert "&lt;script&gt;" in page


# ── send_portal_invite (real function, mocked transport) ───────────────────
def _mock_client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


CFG = {"SUPABASE_URL": "https://proj.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "srk",
       "PORTAL_INVITE_REDIRECT": REDIRECT}


@pytest.mark.anyio
async def test_invite_unset_config_no_http():
    seen = []
    c = _mock_client(lambda req: seen.append(req) or httpx.Response(200))
    for cfg in ({}, {**CFG, "SUPABASE_URL": ""}, {**CFG, "SUPABASE_SERVICE_ROLE_KEY": ""}):
        r = await ss.send_portal_invite("a@b.co", "A", cfg, c)
        assert r == {"sent": False, "reason": "SUPABASE_* not set"}
    assert seen == []


@pytest.mark.anyio
async def test_invite_request_shape():
    seen = []

    def handler(req):
        seen.append(req)
        return httpx.Response(200, json={"id": "u1"})

    r = await ss.send_portal_invite("a@b.co", "Ada", CFG, _mock_client(handler))
    assert r == {"sent": True, "status": 200}
    req = seen[0]
    assert req.method == "POST" and req.url.path == "/auth/v1/invite"
    assert req.url.params["redirect_to"] == REDIRECT
    assert req.headers["apikey"] == "srk" and req.headers["authorization"] == "Bearer srk"
    body = json.loads(req.content)
    assert body == {"email": "a@b.co", "data": {"name": "Ada", "source": "stripe_diy"}, "redirect_to": REDIRECT}


@pytest.mark.anyio
async def test_invite_accepts_created_response():
    c = _mock_client(lambda req: httpx.Response(201, json={"id": "u1"}))
    assert await ss.send_portal_invite("a@b.co", "Ada", CFG, c) == {"sent": True, "status": 201}


@pytest.mark.anyio
@pytest.mark.parametrize("status", [400, 422])
async def test_invite_already_registered(status):
    c = _mock_client(lambda req: httpx.Response(status, json={"msg": "A user with this email address has already been registered"}))
    assert await ss.send_portal_invite("a@b.co", "", CFG, c) == {"sent": False, "status": status, "reason": "already registered"}


@pytest.mark.anyio
async def test_invite_errors_never_raise_or_leak_key():
    def boom(req):
        raise httpx.ConnectError("down", request=req)

    r = await ss.send_portal_invite("a@b.co", "", CFG, _mock_client(boom))
    assert r["sent"] is False and "srk" not in json.dumps(r)
    r = await ss.send_portal_invite("a@b.co", "", CFG, _mock_client(lambda req: httpx.Response(500, text="srk")))
    assert r == {"sent": False, "status": 500, "reason": "supabase error 500"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


# ── health ─────────────────────────────────────────────────────────────────
def test_health_flags(client, env, monkeypatch):
    async def strategy_tables_reachable():
        return True

    monkeypatch.setattr(hos.strategy_api, "strategy_tables_reachable", strategy_tables_reachable)
    r = client.get("/health")
    assert r.status_code == 200
    integ = r.json()["integrations"]
    assert integ["stripe_webhook"] is True and integ["supabase_invite"] is True
    assert integ["strategies"] is True
    monkeypatch.setattr(ss, "STRIPE_WEBHOOK_SECRET", "")
    monkeypatch.setattr(ss, "SUPABASE_SERVICE_ROLE_KEY", "")
    integ = client.get("/health").json()["integrations"]
    assert integ["stripe_webhook"] is False and integ["supabase_invite"] is False
    assert integ["strategies"] is True
