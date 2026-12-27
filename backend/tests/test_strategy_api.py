"""Protected paper strategy API tests; no Supabase network access."""

import asyncio
import os
import subprocess
import sys

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import hercules_os as hos
import strategy_api
from prop_rules import evaluate_prop_rules
from strategy_metrics import calculate_stats

TOKEN = "test-token"
SECRET = "service-role-secret-test"
STRATEGY_ID = "00000000-0000-0000-0000-000000000001"
TRADE_ID = "00000000-0000-0000-0000-000000000002"
HEADERS = {"X-Hercules-Token": TOKEN}
TRADE = {
    "id": TRADE_ID, "strategy_id": STRATEGY_ID, "trade_date": "2026-12-01",
    "ticker": "ABC", "direction": "LONG", "entry": 100, "stop": 95,
    "target": 110, "status": "OPEN", "result_pct": None, "cost_pct": 0.1,
    "created_at": "2026-12-01T10:00:00Z",
}


@pytest.fixture
def store(monkeypatch):
    monkeypatch.setattr(hos, "HERCULES_TOKEN", TOKEN)
    monkeypatch.setattr(hos, "HMAC_SECRET", "test-hmac-secret")
    monkeypatch.setattr(hos, "NTFY_TOPIC", "")
    monkeypatch.setattr(hos, "N8N_DECISION_WEBHOOK", "")
    monkeypatch.setattr(hos, "APPROVALS", {})
    strategy_api.ACTIVE_STRATEGY_APPROVALS.clear()
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_SECRET_KEY", SECRET)
    data = {
        "strategies": [{"id": STRATEGY_ID, "name": "Test", "rules": {}, "status": "idea"}],
        "paper_trades": [TRADE.copy()],
        "veto_log": [],
    }

    async def fake_request(method, table, *, params=None, json=None):
        rows = data[table]
        selected = rows
        query = params or {}
        for key, value in query.items():
            if key in {"offset", "limit"}:
                continue
            if value.startswith("eq."):
                selected = [row for row in selected if str(row.get(key)) == value[3:]]
            elif value.startswith("gte."):
                selected = [row for row in selected if row.get(key, "") >= value[4:]]
        offset = int(query.get("offset", 0))
        limit = int(query.get("limit", 2))
        selected = selected[offset:offset + limit]
        if method == "POST":
            row = {"id": f"new-{table}", **json}
            rows.append(row)
            return [row]
        if method == "PATCH":
            for row in selected:
                row.update(json)
        return [row.copy() for row in selected]

    monkeypatch.setattr(strategy_api, "_request", fake_request)
    return data


@pytest.fixture
def client(store):
    return TestClient(hos.app)


@pytest.mark.parametrize("missing", ["both", "url", "key", "none"])
def test_strategy_supabase_environment_is_isolated(missing):
    env = os.environ.copy()
    env["SUPABASE_URL"] = "https://other-project.invalid"
    env["SUPABASE_SERVICE_ROLE_KEY"] = "old-test-key"
    env["STRATEGY_SUPABASE_URL"] = "https://strategy-project.invalid"
    env["STRATEGY_SUPABASE_SECRET_KEY"] = "sb_secret_fake"
    env["HERCULES_TOKEN"] = TOKEN
    env["TEST_MISSING"] = missing
    if missing in ("both", "url"):
        env.pop("STRATEGY_SUPABASE_URL")
    if missing in ("both", "key"):
        env.pop("STRATEGY_SUPABASE_SECRET_KEY")

    script = """
import os
import httpx
from fastapi.testclient import TestClient
import hercules_os as hos
import strategy_api

requests = []
original = httpx.AsyncClient
def handle(request):
    requests.append(request)
    return httpx.Response(200, json=[])
strategy_api.httpx.AsyncClient = lambda **kwargs: original(
    transport=httpx.MockTransport(handle), **kwargs
)
client = TestClient(hos.app)
response = client.get("/api/strategies", headers={"X-Hercules-Token": "test-token"})
health = client.get("/health")
if os.environ["TEST_MISSING"] == "none":
    assert response.status_code == 200
    assert health.json()["integrations"]["strategies"] is True
    assert len(requests) == 4
    assert all(str(request.url).startswith("https://strategy-project.invalid/") for request in requests)
    assert all(request.headers["apikey"] == "sb_secret_fake" for request in requests)
    assert all("authorization" not in request.headers for request in requests)
else:
    assert response.status_code == 503
    assert health.json()["integrations"]["strategies"] is False
    assert not requests
assert "old-test-key" not in response.text
assert "sb_secret_fake" not in response.text
assert "old-test-key" not in health.text
assert "sb_secret_fake" not in health.text
"""
    result = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "old-test-key" not in result.stderr
    assert "sb_secret_fake" not in result.stderr


@pytest.mark.parametrize(
    ("service_role_key", "expected_authorization"),
    [
        ("sb_secret_test-key", None),
        ("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ0ZXN0In0.signature",
         "Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ0ZXN0In0.signature"),
    ],
)
def test_health_probes_all_strategy_tables_without_leaking_config(
    monkeypatch, caplog, service_role_key, expected_authorization
):
    url = "https://health-test.supabase.invalid"
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_URL", url)
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_SECRET_KEY", service_role_key)
    requests = []
    original = httpx.AsyncClient

    def handle(request):
        requests.append(request)
        return httpx.Response(200, json=[])

    monkeypatch.setattr(strategy_api.httpx, "AsyncClient",
                        lambda **kwargs: original(transport=httpx.MockTransport(handle), **kwargs))
    response = TestClient(hos.app).get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok" and data["service"] == "hercules-os"
    assert "version" in data and "time" in data
    assert data["integrations"]["strategies"] is True
    assert {request.url.path for request in requests} == {
        "/rest/v1/strategies", "/rest/v1/paper_trades", "/rest/v1/veto_log"
    }
    assert len(requests) == 3
    for request in requests:
        assert request.method == "GET"
        assert dict(request.url.params) == {"select": "id", "limit": "0"}
        assert request.headers["apikey"] == service_role_key
        if expected_authorization:
            assert request.headers["authorization"] == expected_authorization
        else:
            assert "authorization" not in request.headers
    assert service_role_key not in response.text and url not in response.text
    assert service_role_key not in caplog.text and url not in caplog.text


@pytest.mark.parametrize("missing", ["STRATEGY_SUPABASE_URL", "STRATEGY_SUPABASE_SECRET_KEY"])
def test_health_strategy_tables_missing_config(monkeypatch, missing, caplog):
    url = "https://health-test.supabase.invalid"
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_URL", url)
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_SECRET_KEY", SECRET)
    monkeypatch.setattr(strategy_api, missing, "")
    response = TestClient(hos.app).get("/health")

    assert response.status_code == 200
    assert response.json()["integrations"]["strategies"] is False
    assert SECRET not in response.text and url not in response.text
    assert SECRET not in caplog.text and url not in caplog.text


@pytest.mark.parametrize("failed_table", ["strategies", "paper_trades", "veto_log"])
def test_health_strategy_table_failure(monkeypatch, failed_table, caplog):
    url = "https://health-test.supabase.invalid"
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_URL", url)
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_SECRET_KEY", SECRET)
    original = httpx.AsyncClient

    def handle(request):
        if request.url.path.endswith(f"/{failed_table}"):
            return httpx.Response(500, text=f"{url} {SECRET}")
        return httpx.Response(200, json=[])

    monkeypatch.setattr(strategy_api.httpx, "AsyncClient",
                        lambda **kwargs: original(transport=httpx.MockTransport(handle), **kwargs))
    response = TestClient(hos.app).get("/health")

    assert response.status_code == 200
    assert response.json()["integrations"]["strategies"] is False
    assert SECRET not in response.text and url not in response.text
    assert SECRET not in caplog.text and url not in caplog.text


def test_health_strategy_connection_failure_is_safe(monkeypatch, caplog):
    url = "https://health-test.supabase.invalid"
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_URL", url)
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_SECRET_KEY", SECRET)
    original = httpx.AsyncClient

    def handle(request):
        raise httpx.ConnectError(f"{url} {SECRET}", request=request)

    monkeypatch.setattr(strategy_api.httpx, "AsyncClient",
                        lambda **kwargs: original(transport=httpx.MockTransport(handle), **kwargs))
    response = TestClient(hos.app).get("/health")

    assert response.status_code == 200
    assert response.json()["integrations"]["strategies"] is False
    assert SECRET not in response.text and url not in response.text
    assert SECRET not in caplog.text and url not in caplog.text


@pytest.mark.anyio
async def test_strategy_health_probes_tables_concurrently(store, monkeypatch):
    active = maximum_active = 0

    async def delayed_request(method, table, *, params=None, json=None):
        nonlocal active, maximum_active
        active += 1
        maximum_active = max(maximum_active, active)
        await asyncio.sleep(0.01)
        active -= 1
        return []

    monkeypatch.setattr(strategy_api, "_request", delayed_request)

    assert await strategy_api.strategy_tables_reachable() is True
    assert maximum_active == 3


@pytest.mark.anyio
async def test_strategy_health_has_one_overall_timeout(store, monkeypatch):
    cancelled = set()

    async def slow_request(method, table, *, params=None, json=None):
        try:
            await asyncio.sleep(0.1)
            return []
        except asyncio.CancelledError:
            cancelled.add(table)
            raise

    monkeypatch.setattr(strategy_api, "HEALTH_PROBE_TIMEOUT", 0.01)
    monkeypatch.setattr(strategy_api, "_request", slow_request)

    assert await strategy_api.strategy_tables_reachable() is False
    assert cancelled == {"strategies", "paper_trades", "veto_log"}


@pytest.mark.parametrize("method,path", [
    ("GET", "/api/strategies"), ("POST", "/api/strategies"),
    ("GET", f"/api/strategies/{STRATEGY_ID}"),
    ("GET", "/api/paper-trades"), ("POST", "/api/paper-trades"),
    ("PATCH", f"/api/paper-trades/{TRADE_ID}"),
    ("GET", "/api/veto-log"), ("POST", "/api/veto-log"),
    ("GET", f"/api/strategies/{STRATEGY_ID}/stats"),
    ("GET", f"/api/strategies/{STRATEGY_ID}/prop-check"),
    ("POST", f"/api/strategies/{STRATEGY_ID}/promote"),
])
def test_routes_require_token(client, method, path):
    assert client.request(method, path).status_code == 401
    assert client.request(method, path, headers={"X-Hercules-Token": "bad"}).status_code == 401


def test_strategies_list_create_get(client):
    assert client.get("/api/strategies", headers=HEADERS).json()[0]["id"] == STRATEGY_ID
    created = client.post("/api/strategies", headers=HEADERS, json={"name": "New", "rules": {"a": 1}})
    assert created.status_code == 200
    assert created.json()["status"] == "idea"
    assert created.json()["rules"] == {"a": 1}
    assert client.get(f"/api/strategies/{STRATEGY_ID}", headers=HEADERS).json()["name"] == "Test"
    assert SECRET not in created.text


@pytest.mark.parametrize("status", ["pending_approval", "approved", "rejected", "retired"])
def test_strategy_create_cannot_skip_promotion_approval(client, store, status):
    response = client.post(
        "/api/strategies",
        headers=HEADERS,
        json={"name": "Unreviewed", "rules": {}, "status": status},
    )

    assert response.status_code == 422
    assert len(store["strategies"]) == 1


def test_paper_trade_list_create_patch(client, store):
    assert client.get("/api/paper-trades", headers=HEADERS).json()[0]["id"] == TRADE_ID
    body = {k: v for k, v in TRADE.items() if k not in {"id", "created_at", "result_pct", "cost_pct"}}
    created = client.post("/api/paper-trades", headers=HEADERS, json=body)
    assert created.status_code == 200
    assert created.json()["ticker"] == "ABC"
    patched = client.patch(f"/api/paper-trades/{TRADE_ID}", headers=HEADERS,
                           json={"status": "HIT TARGET", "result_pct": 10})
    assert patched.status_code == 200
    assert patched.json()["result_pct"] == 10
    assert store["paper_trades"][0]["status"] == "HIT TARGET"
    assert SECRET not in patched.text


def test_paper_trade_cost_must_be_nonnegative(client, store):
    body = {k: v for k, v in TRADE.items() if k not in {"id", "created_at"}}
    body["cost_pct"] = -0.1

    response = client.post("/api/paper-trades", headers=HEADERS, json=body)

    assert response.status_code == 422
    assert len(store["paper_trades"]) == 1


def test_create_closed_trade_requires_numeric_result(client, store):
    body = {
        "strategy_id": STRATEGY_ID,
        "trade_date": "2026-12-01",
        "ticker": "ABC",
        "direction": "LONG",
        "entry": 100,
        "stop": 95,
        "target": 110,
        "status": "HIT TARGET",
    }

    response = client.post("/api/paper-trades", headers=HEADERS, json=body)

    assert response.status_code == 422
    assert len(store["paper_trades"]) == 1


def test_patch_requires_numeric_result_for_closed_merged_trade(client, store):
    url = f"/api/paper-trades/{TRADE_ID}"
    assert client.patch(url, headers=HEADERS, json={"status": "STOPPED"}).status_code == 422
    assert client.patch(url, headers=HEADERS, json={"status": "STOPPED", "result_pct": True}).status_code == 422
    assert store["paper_trades"][0]["status"] == "OPEN"
    store["paper_trades"][0].update(status="STOPPED", result_pct=-5)
    assert client.patch(url, headers=HEADERS, json={"status": "HIT TARGET"}).status_code == 200
    assert client.patch(url, headers=HEADERS, json={"result_pct": None}).status_code == 422
    assert client.patch(url, headers=HEADERS, json={"notes": "not allowed"}).status_code == 422
    assert client.patch(url, headers=HEADERS, json={}).status_code == 422


def test_veto_create_list_and_since_validation(client):
    body = {"trade_date": "2026-12-02", "ticker": "ABC", "direction": "SHORT",
            "seat": "risk", "reason": "risk too high", "strategy_id": STRATEGY_ID}
    assert client.post("/api/veto-log", headers=HEADERS, json=body).json()["reason"] == body["reason"]
    assert len(client.get("/api/veto-log?since=2026-12-01", headers=HEADERS).json()) == 1
    assert client.get("/api/veto-log?since=2026-12-03", headers=HEADERS).json() == []
    assert client.get("/api/veto-log?since=not-a-date", headers=HEADERS).status_code == 422


def test_stats_and_prop_check_use_only_strategy_trades(client, store):
    store["paper_trades"][0].update(status="HIT TARGET", result_pct=10)
    store["paper_trades"].append({**TRADE, "strategy_id": "another", "status": "STOPPED", "result_pct": -5})
    trades = store["paper_trades"][:1]
    assert client.get(f"/api/strategies/{STRATEGY_ID}/stats", headers=HEADERS).json() == calculate_stats(trades)
    assert client.get(f"/api/strategies/{STRATEGY_ID}/prop-check", headers=HEADERS).json() == evaluate_prop_rules(trades)


def test_stats_fetches_all_postgrest_pages(client, store, monkeypatch):
    monkeypatch.setattr(strategy_api, "PAGE_SIZE", 2)
    store["paper_trades"].extend([
        {**TRADE, "id": f"trade-{index}", "status": "HIT TARGET", "result_pct": 2}
        for index in range(3)
    ])

    response = client.get(f"/api/strategies/{STRATEGY_ID}/stats", headers=HEADERS)

    assert response.status_code == 200
    assert response.json()["closed_trades"] == 3


@pytest.mark.parametrize("path", [
    "/api/strategies/00000000-0000-0000-0000-000000000099",
    "/api/strategies/00000000-0000-0000-0000-000000000099/stats",
    "/api/strategies/00000000-0000-0000-0000-000000000099/prop-check",
])
def test_unknown_strategy_is_404(client, path):
    assert client.get(path, headers=HEADERS).status_code == 404


def test_unknown_trade_is_404(client):
    assert client.patch("/api/paper-trades/00000000-0000-0000-0000-000000000099",
                        headers=HEADERS, json={"status": "OPEN"}).status_code == 404


def test_postgrest_errors_are_explicit_and_never_leak_secret(monkeypatch):
    monkeypatch.setattr(hos, "HERCULES_TOKEN", TOKEN)
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_URL", "")
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_SECRET_KEY", SECRET)
    client = TestClient(hos.app)
    response = client.get("/api/strategies", headers=HEADERS)
    assert response.status_code == 503
    assert SECRET not in response.text

    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_URL", "https://example.supabase.co")
    original = httpx.AsyncClient

    def use_transport(handler):
        monkeypatch.setattr(strategy_api.httpx, "AsyncClient",
                            lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs))

    def bad_response(request):
        assert request.headers["apikey"] == SECRET
        assert "authorization" not in request.headers
        return httpx.Response(400, text=SECRET)

    use_transport(bad_response)
    response = client.get("/api/strategies", headers=HEADERS)
    assert response.status_code == 502 and SECRET not in response.text

    def disconnected(request):
        raise httpx.ConnectError(SECRET, request=request)

    use_transport(disconnected)
    response = client.get("/api/strategies", headers=HEADERS)
    assert response.status_code == 503 and SECRET not in response.text


def test_invalid_supabase_url_does_not_expose_config(monkeypatch):
    monkeypatch.setattr(hos, "HERCULES_TOKEN", TOKEN)
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_URL", "https://[invalid")
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_SECRET_KEY", SECRET)
    response = TestClient(hos.app).get("/api/strategies", headers=HEADERS)
    assert response.status_code == 503
    assert SECRET not in response.text


@pytest.mark.parametrize("body", [b"not json", b'{"detail": "bad"}'])
def test_invalid_postgrest_response_is_not_success(monkeypatch, body):
    monkeypatch.setattr(hos, "HERCULES_TOKEN", TOKEN)
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(strategy_api, "STRATEGY_SUPABASE_SECRET_KEY", SECRET)
    original = httpx.AsyncClient
    monkeypatch.setattr(strategy_api.httpx, "AsyncClient", lambda **kwargs: original(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, content=body)), **kwargs))
    response = TestClient(hos.app).get("/api/strategies", headers=HEADERS)
    assert response.status_code == 502 and SECRET not in response.text


def test_cors_allows_patch(client):
    response = client.options(f"/api/paper-trades/{TRADE_ID}", headers={
        "Origin": hos.ALLOWED_ORIGINS[0], "Access-Control-Request-Method": "PATCH",
    })
    assert response.status_code == 200
    assert "PATCH" in response.headers["access-control-allow-methods"]


def set_closed_results(store, results):
    store["paper_trades"] = [
        {**TRADE, "id": f"trade-{index}", "status": "HIT TARGET",
         "result_pct": result, "cost_pct": 0}
        for index, result in enumerate(results)
    ]


def promote(client):
    return client.post(f"/api/strategies/{STRATEGY_ID}/promote", headers=HEADERS)


@pytest.mark.parametrize("results,reason", [
    ([1] * 29, "closed"),
    ([0] * 30, "expectancy"),
    ([-1] * 30, "expectancy"),
    ([1] * 29 + [-6], "drawdown"),
    ([1] * 29 + [-7], "drawdown"),
])
def test_promote_failing_gate_has_reasons_and_no_side_effects(client, store, monkeypatch, results, reason):
    set_closed_results(store, results)
    original = strategy_api._request
    writes = []

    async def track_request(method, table, *, params=None, json=None):
        if method != "GET":
            writes.append((method, table))
        return await original(method, table, params=params, json=json)

    monkeypatch.setattr(strategy_api, "_request", track_request)
    response = promote(client)
    assert response.status_code == 200
    body = response.json()
    assert body["passed"] is False
    assert any(reason in item.lower() for item in body["reasons"])
    assert body["stats"] == calculate_stats(store["paper_trades"])
    assert store["strategies"][0]["status"] == "idea"
    assert hos.APPROVALS == {}
    assert writes == []


@pytest.mark.parametrize("stats", [
    {},
    {"closed_trades": 30, "expectancy_pct": None, "max_drawdown_pct": 0},
    {"closed_trades": 30, "expectancy_pct": 1, "max_drawdown_pct": None},
    {"closed_trades": True, "expectancy_pct": 1, "max_drawdown_pct": 0},
    {"closed_trades": 30, "expectancy_pct": float("nan"), "max_drawdown_pct": 0},
])
def test_promote_missing_or_invalid_stats_fail_closed(client, store, monkeypatch, stats):
    monkeypatch.setattr(strategy_api.strategy_metrics, "calculate_stats", lambda trades: stats)
    response = promote(client)
    assert response.status_code == 200
    assert response.json()["passed"] is False
    assert response.json()["reasons"]
    expected = {key: None if isinstance(value, float) and value != value else value
                for key, value in stats.items()}
    assert response.json()["stats"] == expected
    if not stats:
        assert len(response.json()["reasons"]) == 3
    assert store["strategies"][0]["status"] == "idea"
    assert hos.APPROVALS == {}


def test_promote_passing_and_repeat_create_fresh_approvals(client, store):
    set_closed_results(store, [1] * 30)
    first = promote(client)
    assert first.status_code == 200 and first.json()["passed"] is True
    assert store["strategies"][0]["status"] == "pending_approval"
    assert len(hos.APPROVALS) == 1
    approval = first.json()["approval"]
    assert approval["action"] == {"type": "strategy_promotion", "strategy_id": STRATEGY_ID}
    assert "strategy" in approval["title"].lower()
    assert all(value in approval["detail"] for value in ("30", "1.0", "0.0"))

    second = promote(client)
    assert second.status_code == 200 and second.json()["passed"] is True
    assert second.json()["approval"]["id"] != approval["id"]
    assert len(hos.APPROVALS) == 2


def test_promote_recovers_after_approval_loss(client, store):
    set_closed_results(store, [1] * 30)
    assert promote(client).status_code == 200
    hos.APPROVALS.clear()
    response = promote(client)
    assert response.status_code == 200 and response.json()["passed"] is True
    assert len(hos.APPROVALS) == 1
    assert store["strategies"][0]["status"] == "pending_approval"


def test_promote_update_failure_does_not_create_approval(client, store, monkeypatch):
    set_closed_results(store, [1] * 30)
    original = strategy_api._request

    async def failing_request(method, table, *, params=None, json=None):
        if method == "PATCH" and table == "strategies":
            raise HTTPException(502, "Supabase request failed")
        return await original(method, table, params=params, json=json)

    monkeypatch.setattr(strategy_api, "_request", failing_request)
    response = promote(client)
    assert response.status_code == 502
    assert store["strategies"][0]["status"] == "idea"
    assert hos.APPROVALS == {}


def test_approval_creation_failure_restores_previous_strategy_status(client, store, monkeypatch):
    set_closed_results(store, [1] * 30)

    async def failing_approval(*args, **kwargs):
        raise HTTPException(503, "Approval service unavailable")

    monkeypatch.setattr(hos, "create_approval_record", failing_approval)

    response = promote(client)

    assert response.status_code == 503
    assert store["strategies"][0]["status"] == "idea"
    assert hos.APPROVALS == {}


def test_repromotion_supersedes_stale_approval(client, store):
    set_closed_results(store, [1] * 30)
    first_id = promote(client).json()["approval"]["id"]
    second_id = promote(client).json()["approval"]["id"]

    assert first_id != second_id
    assert hos.APPROVALS[first_id]["status"] == "superseded"
    assert strategy_api.ACTIVE_STRATEGY_APPROVALS[STRATEGY_ID] == second_id

    stale = client.post(
        f"/api/approvals/{first_id}/decide",
        params={"d": "reject", "sig": hos.sign(first_id, "reject")},
    )
    assert stale.status_code == 200
    assert stale.json()["status"] == "superseded"
    assert store["strategies"][0]["status"] == "pending_approval"

    current = client.post(
        f"/api/approvals/{second_id}/decide",
        params={"d": "approve", "sig": hos.sign(second_id, "approve")},
    )
    assert current.status_code == 200
    assert store["strategies"][0]["status"] == "approved"


@pytest.mark.parametrize("decision,status", [("approve", "approved"), ("reject", "rejected")])
def test_promote_decision_updates_strategy(client, store, decision, status):
    set_closed_results(store, [1] * 30)
    approval_id = promote(client).json()["approval"]["id"]
    response = client.post(f"/api/approvals/{approval_id}/decide",
                           params={"d": decision, "sig": hos.sign(approval_id, decision)})
    assert response.status_code == 200
    assert response.json()["status"] == status
    assert store["strategies"][0]["status"] == status


@pytest.mark.anyio
async def test_strategy_decision_finalizes_approval_under_lifecycle_lock(client, store):
    set_closed_results(store, [1] * 30)
    approval = promote(client).json()["approval"]

    await strategy_api.strategy_promotion_decision(approval, "approve")

    assert approval["status"] == "approved"
    assert approval["decided_at"] is not None
    assert store["strategies"][0]["status"] == "approved"


@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_promote_decision_failure_stays_pending_and_can_retry(client, store, monkeypatch, decision):
    set_closed_results(store, [1] * 30)
    approval_id = promote(client).json()["approval"]["id"]
    original = strategy_api._request

    async def failing_request(method, table, *, params=None, json=None):
        if method == "PATCH" and table == "strategies":
            raise HTTPException(503, "Supabase connection failed")
        return await original(method, table, params=params, json=json)

    monkeypatch.setattr(strategy_api, "_request", failing_request)
    params = {"d": decision, "sig": hos.sign(approval_id, decision)}
    response = client.post(f"/api/approvals/{approval_id}/decide", params=params)
    assert response.status_code == 503
    assert response.json()["detail"] == "Supabase connection failed"
    assert hos.APPROVALS[approval_id]["status"] == "pending"
    assert hos.APPROVALS[approval_id]["decided_at"] is None
    assert store["strategies"][0]["status"] == "pending_approval"

    monkeypatch.setattr(strategy_api, "_request", original)
    retry = client.post(f"/api/approvals/{approval_id}/decide", params=params)
    assert retry.status_code == 200
    assert store["strategies"][0]["status"] == ("approved" if decision == "approve" else "rejected")


def test_promote_decision_missing_strategy_stays_pending(client, store):
    set_closed_results(store, [1] * 30)
    approval_id = promote(client).json()["approval"]["id"]
    store["strategies"].clear()
    response = client.post(f"/api/approvals/{approval_id}/decide",
                           params={"d": "approve", "sig": hos.sign(approval_id, "approve")})
    assert response.status_code == 404
    assert hos.APPROVALS[approval_id]["status"] == "pending"
