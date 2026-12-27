from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from numbers import Real


CLOSED_STATUSES = {"HIT TARGET", "STOPPED"}


def _number(value: object) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (Real, Decimal)):
        return None
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    return number if number.is_finite() else None


def _created_at(value: str | datetime) -> datetime:
    timestamp = value if isinstance(value, datetime) else datetime.fromisoformat(value.replace("Z", "+00:00"))
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return timestamp.astimezone(timezone.utc)


def calculate_stats(trades: list[dict]) -> dict:
    closed = [
        trade
        for trade in trades
        if trade.get("status") in CLOSED_STATUSES
        and _number(trade.get("result_pct")) is not None
    ]
    closed.sort(key=lambda trade: (trade["trade_date"], _created_at(trade["created_at"])))

    if not closed:
        return {
            "closed_trades": 0,
            "wins": 0,
            "win_rate_pct": 0.0,
            "average_net_result_pct": None,
            "expectancy_pct": None,
            "max_drawdown_pct": None,
        }

    results = []
    for trade in closed:
        result = _number(trade["result_pct"])
        cost_value = trade.get("cost_pct")
        cost = Decimal(0) if cost_value is None else _number(cost_value)
        if result is None:
            raise ValueError("result_pct must be a finite numeric value")
        if cost is None:
            raise ValueError("cost_pct must be a finite numeric value")
        if cost < 0:
            raise ValueError("cost_pct must be nonnegative")
        results.append(result - cost)
    wins = sum(result > 0 for result in results)
    average = sum(results, Decimal(0)) / len(results)
    cumulative = peak = max_drawdown = Decimal(0)
    for result in results:
        cumulative += result
        peak = max(peak, cumulative)
        max_drawdown = max(max_drawdown, peak - cumulative)

    return {
        "closed_trades": len(results),
        "wins": wins,
        "win_rate_pct": wins / len(results) * 100,
        "average_net_result_pct": float(average),
        "expectancy_pct": float(average),
        "max_drawdown_pct": float(max_drawdown),
    }
