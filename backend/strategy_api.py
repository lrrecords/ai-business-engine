"""Protected paper-only strategy records and offline analysis."""

import asyncio
import os
from datetime import date
from math import isfinite
from typing import Annotated, Any, Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

import prop_rules
import strategy_metrics


STRATEGY_SUPABASE_URL = os.getenv("STRATEGY_SUPABASE_URL", "").rstrip("/")
STRATEGY_SUPABASE_SECRET_KEY = os.getenv("STRATEGY_SUPABASE_SECRET_KEY", "")


def _hos():
    import hercules_os
    return hercules_os


def require_strategy_token(x_hercules_token: str | None = Header(default=None)) -> None:
    _hos().require_token(x_hercules_token)


router = APIRouter(prefix="/api", dependencies=[Depends(require_strategy_token)])

StrategyCreateStatus = Literal["idea", "paper"]
TradeStatus = Literal["OPEN", "HIT TARGET", "STOPPED", "WATCH"]
Number = Annotated[float, Field(strict=True, allow_inf_nan=False)]
CostNumber = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0)]
LIST_PAGE_SIZE = 100
PAGE_SIZE = 1000
HEALTH_PROBE_TIMEOUT = 10.5
PROMOTION_CONFIG = {
    "min_closed_trades": 30,
    "min_expectancy_pct": 0.0,
    "max_drawdown_pct": 6.0,
}
STRATEGY_APPROVAL_LOCK = asyncio.Lock()
ACTIVE_STRATEGY_APPROVALS: dict[str, str] = {}


class StrategyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    description: str | None = None
    rules: Any
    status: StrategyCreateStatus = "idea"


class PaperTradeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategy_id: UUID
    trade_date: date
    ticker: str
    direction: Literal["LONG", "SHORT"]
    entry: Number
    stop: Number
    target: Number
    status: TradeStatus
    result_pct: Number | None = None
    cost_pct: CostNumber | None = None
    notes: str | None = None


class PaperTradePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TradeStatus | None = None
    result_pct: Number | None = None


class VetoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trade_date: date
    ticker: str
    direction: str
    seat: str
    reason: str
    strategy_id: UUID | None = None


async def _request(method: str, table: str, *, params: dict | None = None, json: dict | None = None) -> list[dict]:
    url = STRATEGY_SUPABASE_URL
    key = STRATEGY_SUPABASE_SECRET_KEY
    if not url or not key:
        raise HTTPException(503, "Supabase is not configured")
    headers = {"apikey": key, "Prefer": "return=representation"}
    if key.startswith("eyJ") and key.count(".") == 2:
        headers["Authorization"] = f"Bearer {key}"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.request(
                method, f"{url.rstrip('/')}/rest/v1/{table}",
                params=params, json=json,
                headers=headers,
            )
    except httpx.RequestError:
        raise HTTPException(503, "Supabase connection failed") from None
    if not response.is_success:
        raise HTTPException(502, "Supabase request failed")
    try:
        result = response.json()
    except ValueError:
        raise HTTPException(502, "Invalid Supabase response") from None
    if not isinstance(result, list) or not all(isinstance(row, dict) for row in result):
        raise HTTPException(502, "Invalid Supabase response")
    return result


async def strategy_tables_reachable() -> bool:
    async def probe(table: str) -> bool:
        await _request("GET", table, params={"select": "id", "limit": 0})
        return True

    try:
        results = await asyncio.wait_for(
            asyncio.gather(
                *(probe(table) for table in ("strategies", "paper_trades", "veto_log")),
                return_exceptions=True,
            ),
            timeout=HEALTH_PROBE_TIMEOUT,
        )
    except asyncio.TimeoutError:
        return False
    return all(result is True for result in results)


async def _get_one(table: str, record_id: UUID) -> dict:
    rows = await _request("GET", table, params={"id": f"eq.{record_id}"})
    if not rows:
        raise HTTPException(404, "Record not found")
    return rows[0]


async def _create(table: str, body: BaseModel) -> dict:
    rows = await _request("POST", table, json=body.model_dump(mode="json", exclude_unset=True))
    if not rows:
        raise HTTPException(502, "Invalid Supabase response")
    return rows[0]


@router.get("/strategies")
async def list_strategies(
    limit: Annotated[int, Query(ge=1, le=LIST_PAGE_SIZE)] = LIST_PAGE_SIZE,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return await _request("GET", "strategies", params={"limit": limit, "offset": offset})


@router.post("/strategies")
async def create_strategy(body: StrategyCreate):
    payload = body.model_dump(mode="json", exclude_unset=True)
    payload.setdefault("status", "idea")
    rows = await _request("POST", "strategies", json=payload)
    if not rows:
        raise HTTPException(502, "Invalid Supabase response")
    return rows[0]


@router.get("/strategies/{strategy_id}")
async def get_strategy(strategy_id: UUID):
    return await _get_one("strategies", strategy_id)


@router.get("/paper-trades")
async def list_paper_trades(
    limit: Annotated[int, Query(ge=1, le=LIST_PAGE_SIZE)] = LIST_PAGE_SIZE,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return await _request("GET", "paper_trades", params={"limit": limit, "offset": offset})


@router.post("/paper-trades")
async def create_paper_trade(body: PaperTradeCreate):
    if (body.status in strategy_metrics.CLOSED_STATUSES
            and strategy_metrics._number(body.result_pct) is None):
        raise HTTPException(422, "Closed trades require a numeric result_pct")
    return await _create("paper_trades", body)


@router.patch("/paper-trades/{trade_id}")
async def patch_paper_trade(trade_id: UUID, body: PaperTradePatch):
    updates = body.model_dump(exclude_unset=True)
    if not updates or ("status" in updates and updates["status"] is None):
        raise HTTPException(422, "Provide a valid status and/or result_pct")
    trade = await _get_one("paper_trades", trade_id)
    merged = {**trade, **updates}
    if (merged.get("status") in strategy_metrics.CLOSED_STATUSES
            and strategy_metrics._number(merged.get("result_pct")) is None):
        raise HTTPException(422, "Closed trades require a numeric result_pct")
    rows = await _request("PATCH", "paper_trades", params={"id": f"eq.{trade_id}"}, json=updates)
    if not rows:
        raise HTTPException(404, "Record not found")
    return rows[0]


@router.post("/veto-log")
async def create_veto(body: VetoCreate):
    return await _create("veto_log", body)


@router.get("/veto-log")
async def list_vetoes(
    since: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}-\d{2}$")] = None,
    limit: Annotated[int, Query(ge=1, le=LIST_PAGE_SIZE)] = LIST_PAGE_SIZE,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    if since is not None:
        try:
            date.fromisoformat(since)
        except ValueError:
            raise HTTPException(422, "since must be a valid ISO date") from None
    params = {"trade_date": f"gte.{since}"} if since else {}
    params.update({"limit": limit, "offset": offset})
    return await _request("GET", "veto_log", params=params)


async def _request_all(table: str, *, params: dict | None = None) -> list[dict]:
    rows = []
    offset = 0
    while True:
        page = await _request(
            "GET", table,
            params={**(params or {}), "limit": PAGE_SIZE, "offset": offset},
        )
        rows.extend(page)
        if len(page) < PAGE_SIZE:
            return rows
        offset += PAGE_SIZE


async def _strategy_trades(strategy_id: UUID) -> list[dict]:
    await _get_one("strategies", strategy_id)
    return await _request_all("paper_trades", params={"strategy_id": f"eq.{strategy_id}"})


@router.get("/strategies/{strategy_id}/stats")
async def strategy_stats(strategy_id: UUID):
    trades = await _strategy_trades(strategy_id)
    try:
        return strategy_metrics.calculate_stats(trades)
    except (ValueError, TypeError, KeyError, AttributeError):
        raise HTTPException(502, "Invalid paper trade data") from None


async def _update_strategy_status(strategy_id: UUID, status: str) -> dict:
    rows = await _request("PATCH", "strategies", params={"id": f"eq.{strategy_id}"}, json={"status": status})
    if not rows:
        raise HTTPException(404, "Record not found")
    return rows[0]


async def strategy_promotion_decision(approval: dict, decision: str) -> None:
    strategy_id = UUID(approval["action"]["strategy_id"])
    async with STRATEGY_APPROVAL_LOCK:
        strategy_key = str(strategy_id)
        if ACTIVE_STRATEGY_APPROVALS.get(strategy_key) != approval["id"]:
            raise HTTPException(409, "This promotion approval is no longer active")
        status = "approved" if decision == "approve" else "rejected"
        await _update_strategy_status(strategy_id, status)
        approval["status"] = status
        approval["decided_at"] = _hos().now_iso()
        approval["history"].append({"at": approval["decided_at"], "event": status, "via": "ntfy"})
        ACTIVE_STRATEGY_APPROVALS.pop(strategy_key, None)


@router.post("/strategies/{strategy_id}/promote")
async def promote_strategy(strategy_id: UUID):
    async with STRATEGY_APPROVAL_LOCK:
        strategy = await _get_one("strategies", strategy_id)
        trades = await _request_all("paper_trades", params={"strategy_id": f"eq.{strategy_id}"})
        try:
            stats = strategy_metrics.calculate_stats(trades)
        except (ValueError, TypeError, KeyError, AttributeError):
            raise HTTPException(502, "Invalid paper trade data") from None
        closed = stats.get("closed_trades")
        expectancy = strategy_metrics._number(stats.get("expectancy_pct"))
        drawdown = strategy_metrics._number(stats.get("max_drawdown_pct"))
        reasons = []
        if isinstance(closed, bool) or not isinstance(closed, int) or closed < PROMOTION_CONFIG["min_closed_trades"]:
            reasons.append(f"At least {PROMOTION_CONFIG['min_closed_trades']} closed trades are required")
        if expectancy is None or expectancy <= PROMOTION_CONFIG["min_expectancy_pct"]:
            reasons.append(f"Expectancy must be greater than {PROMOTION_CONFIG['min_expectancy_pct']}%")
        if drawdown is None or drawdown < 0 or drawdown >= PROMOTION_CONFIG["max_drawdown_pct"]:
            reasons.append(f"Max drawdown must be below {PROMOTION_CONFIG['max_drawdown_pct']}%")
        if reasons:
            stats = {key: None if isinstance(value, float) and not isfinite(value) else value
                     for key, value in stats.items()}
            return {"passed": False, "reasons": reasons, "stats": stats}

        strategy_key = str(strategy_id)
        previous_status = strategy.get("status") or "idea"
        await _update_strategy_status(strategy_id, "pending_approval")
        hos = _hos()
        prior_approval_ids = set(hos.APPROVALS)
        try:
            approval = await hos.create_approval_record(
                {
                    "title": f"Promote paper strategy {strategy_id}?",
                    "detail": f"Closed trades: {closed}; expectancy: {expectancy}%; max drawdown: {drawdown}%",
                    "source": "strategy",
                },
                action={"type": "strategy_promotion", "strategy_id": strategy_key},
            )
        except Exception:
            for approval_id, existing in list(hos.APPROVALS.items()):
                action = existing.get("action") or {}
                if (approval_id not in prior_approval_ids
                        and action.get("type") == "strategy_promotion"
                        and action.get("strategy_id") == strategy_key):
                    hos.APPROVALS.pop(approval_id, None)
            await _update_strategy_status(strategy_id, previous_status)
            raise

        ACTIVE_STRATEGY_APPROVALS[strategy_key] = approval["id"]
        now = hos.now_iso()
        for existing in hos.APPROVALS.values():
            action = existing.get("action") or {}
            if (existing["id"] != approval["id"]
                    and existing["status"] == "pending"
                    and action.get("type") == "strategy_promotion"
                    and action.get("strategy_id") == strategy_key):
                existing["status"] = "superseded"
                existing["decided_at"] = now
                existing["history"].append({"at": now, "event": "superseded"})
        return {"passed": True, "reasons": [], "stats": stats, "approval": approval}


@router.get("/strategies/{strategy_id}/prop-check")
async def prop_check(strategy_id: UUID):
    trades = await _strategy_trades(strategy_id)
    try:
        return prop_rules.evaluate_prop_rules(trades)
    except (ValueError, TypeError, KeyError, AttributeError):
        raise HTTPException(502, "Invalid paper trade data") from None
