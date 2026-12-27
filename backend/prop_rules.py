"""Replay recorded paper-trade outcomes against fixed-risk account rules."""

from datetime import date, datetime
from decimal import Decimal

from strategy_metrics import CLOSED_STATUSES, _created_at, _number


PROP_CONFIG = {
    "account_size": 10000,
    "risk_per_trade_pct": 1.0,
    "daily_loss_limit_pct": 5.0,
    "static_max_loss_pct": 10.0,
    "phase_one_target_pct": 8.0,
    "phase_two_target_pct": 5.0,
}


def _required_number(value: object, field: str) -> Decimal:
    number = _number(value)
    if number is None:
        raise ValueError(f"{field} must be a finite numeric value")
    return number


def _trade_date(value: object) -> date:
    try:
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError("trade_date must be a valid ISO date") from None


def evaluate_prop_rules(trades: list[dict], risk_per_trade_pct: float | None = None) -> dict:
    """Replay all closed trades; daily P&L is net and drawdown is relative to each phase's peak."""
    risk = _required_number(
        PROP_CONFIG["risk_per_trade_pct"] if risk_per_trade_pct is None else risk_per_trade_pct,
        "risk_per_trade_pct",
    )
    if risk <= 0:
        raise ValueError("risk_per_trade_pct must be positive")

    account = Decimal(str(PROP_CONFIG["account_size"]))
    dollar_risk = account * risk / 100
    floor = account * (1 - Decimal(str(PROP_CONFIG["static_max_loss_pct"])) / 100)
    daily_limit = account * Decimal(str(PROP_CONFIG["daily_loss_limit_pct"])) / 100
    targets = [
        account * (1 + Decimal(str(PROP_CONFIG[key])) / 100)
        for key in ("phase_one_target_pct", "phase_two_target_pct")
    ]

    closed = []
    for trade in trades:
        if trade.get("status") not in CLOSED_STATUSES or trade.get("result_pct") is None:
            continue
        entry = _required_number(trade.get("entry"), "entry")
        stop = _required_number(trade.get("stop"), "stop")
        result = _required_number(trade["result_pct"], "result_pct")
        cost_value = trade.get("cost_pct")
        cost = _required_number(0 if cost_value is None else cost_value, "cost_pct")
        if cost < 0:
            raise ValueError("cost_pct must be nonnegative")
        if entry <= 0:
            raise ValueError("entry must be positive")
        if entry == stop:
            raise ValueError("stop must have a nonzero distance from entry")
        day = _trade_date(trade.get("trade_date"))
        try:
            created = _created_at(trade["created_at"])
        except (KeyError, TypeError, ValueError, AttributeError):
            raise ValueError("created_at must be a valid ISO timestamp") from None
        realized = (result - cost) / (abs(entry - stop) / entry * 100) * dollar_risk
        closed.append((day, created, realized))

    closed.sort(key=lambda item: (item[0], item[1]))
    equity = peak = account
    worst_drawdown = Decimal(0)
    daily_results = {}
    target_dates = [None, None]
    phase = 0
    static_breach = False

    for day, _, realized in closed:
        if phase == 1:
            equity = peak = account
            phase = 2
        equity += realized
        daily_results[day] = daily_results.get(day, Decimal(0)) + realized
        static_breach |= equity < floor
        peak = max(peak, equity)
        worst_drawdown = max(worst_drawdown, (peak - equity) / peak * 100)

        if phase == 0 and equity >= targets[0]:
            target_dates[0] = day.isoformat()
            phase = 1
        elif phase == 2 and target_dates[1] is None and equity >= targets[1]:
            target_dates[1] = day.isoformat()

    worst_daily_loss = max(
        (max(-value, Decimal(0)) for value in daily_results.values()),
        default=Decimal(0),
    )
    breach_reasons = []
    if worst_daily_loss > daily_limit:
        breach_reasons.append("daily loss limit exceeded")
    if static_breach:
        breach_reasons.append("static maximum loss exceeded")

    return {
        "passed": not breach_reasons and all(target_dates),
        "worst_daily_loss_pct": float(worst_daily_loss / account * 100),
        "worst_drawdown_pct": float(worst_drawdown),
        "phase_one_target_date": target_dates[0],
        "phase_two_target_date": target_dates[1],
        "breach_reasons": breach_reasons,
    }
