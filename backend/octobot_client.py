"""
Read-only OctoBot 2.x web-interface client for Hercules OS.

Logs into the OctoBot web UI (password + CSRF form), keeps the session cookie,
and reads trades, open orders, positions and portfolio value history.

SAFETY: this module only ever sends GET requests to OctoBot data endpoints.
The single POST is the login form. It never places, cancels or closes anything.
"""

from __future__ import annotations

import asyncio
import re
import time
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

import httpx

CSRF_RE = re.compile(r'name="csrf_token"[^>]*value="([^"]+)"|value="([^"]+)"[^>]*name="csrf_token"')

# OctoBot locks an IP out after 10 failed logins until it restarts.
# We stop trying well before that and wait for a config change / redeploy.
MAX_LOGIN_FAILURES = 2
CACHE_SECONDS = 60


def _num(v: Any) -> Optional[float]:
    try:
        return float(Decimal(str(v)))
    except (InvalidOperation, ValueError, TypeError):
        return None


class OctoBotClient:
    def __init__(self, base_url: str, password: str):
        self.base_url = base_url.rstrip("/")
        self.password = password
        self._client: Optional[httpx.AsyncClient] = None
        self._logged_in = False
        self._login_failures = 0
        self._lock = asyncio.Lock()
        self._cache: Optional[dict] = None
        self._cache_at = 0.0

    @property
    def configured(self) -> bool:
        return bool(self.base_url and self.password)

    def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(base_url=self.base_url, timeout=20, follow_redirects=False)
        return self._client

    async def _login(self) -> None:
        if self._login_failures >= MAX_LOGIN_FAILURES:
            raise RuntimeError(
                "OctoBot login disabled after repeated failures — check OCTOBOT_PASSWORD, then redeploy hercules-os"
            )
        c = self._http()
        r = await c.get("/login")
        m = CSRF_RE.search(r.text)
        if not m:
            raise RuntimeError(f"OctoBot login page has no CSRF token (HTTP {r.status_code}) — is the password enabled?")
        token = m.group(1) or m.group(2)
        r = await c.post(
            "/login",
            data={"csrf_token": token, "password": self.password, "remember_me": "y"},
            headers={"Referer": f"{self.base_url}/login", "Origin": self.base_url},
        )
        # Success = redirect away from /login. Failure = 200 with the form again.
        if r.status_code in (301, 302, 303) and "/login" not in r.headers.get("location", ""):
            self._logged_in = True
            self._login_failures = 0
            return
        self._login_failures += 1
        self._logged_in = False
        raise RuntimeError("OctoBot rejected the password")

    async def _get_json(self, path: str, params: Optional[dict] = None) -> Any:
        c = self._http()
        for attempt in (1, 2):
            if not self._logged_in:
                await self._login()
            r = await c.get(path, params=params)
            if r.status_code in (301, 302, 303, 401) or "text/html" in r.headers.get("content-type", ""):
                self._logged_in = False  # session expired → log in again once
                if attempt == 2:
                    raise RuntimeError(f"OctoBot session refused for {path}")
                continue
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.json()

    async def snapshot(self, force: bool = False) -> dict:
        if not self.configured:
            return {"connected": False, "reason": "OCTOBOT_URL / OCTOBOT_PASSWORD not set on the server"}
        async with self._lock:
            if not force and self._cache and time.time() - self._cache_at < CACHE_SECONDS:
                return self._cache
            try:
                # Sequential on purpose: one login attempt max, never parallel failed logins.
                trades = await self._get_json("/api/trades")
                orders = await self._get_json("/api/orders")
                positions = await self._get_json("/api/positions")
                history = await self._get_json("/api/historical_portfolio_value", {"currency": "USDT"})
            except Exception as e:  # noqa: BLE001 — report any failure as "not connected"
                return {"connected": False, "reason": str(e)[:300], "checked_at": time.time()}

            trades = trades or []
            orders = orders or []
            positions = positions or []
            history = sorted(history or [], key=lambda h: h.get("time", 0))
            values = [v for v in (_num(h.get("value")) for h in history) if v is not None]

            portfolio = None
            if values:
                start, current = values[0], values[-1]
                portfolio = {
                    "currency": "USDT",
                    "start_value": round(start, 2),
                    "current_value": round(current, 2),
                    "pnl": round(current - start, 2),
                    "pnl_pct": round((current - start) / start * 100, 2) if start else None,
                    "since": history[0].get("time"),
                    "points": [{"t": h.get("time"), "v": _num(h.get("value"))} for h in history[-60:]],
                }

            all_items = trades + orders + positions
            real_count = sum(1 for x in all_items if str(x.get("SoR", "")).lower() == "real")

            result = {
                "connected": True,
                "checked_at": time.time(),
                "mode": "REAL" if real_count else ("SIMULATED" if all_items or values else "SIMULATED (idle)"),
                "real_activity_detected": real_count > 0,
                "portfolio": portfolio,
                "trades_count": len(trades),
                "recent_trades": sorted(trades, key=lambda t: t.get("time", 0), reverse=True)[:10],
                "open_orders_count": len(orders),
                "open_orders": orders[:10],
                "positions": positions[:10],
            }
            self._cache, self._cache_at = result, time.time()
            return result
