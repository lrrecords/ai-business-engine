from decimal import Decimal

import pytest

from strategy_metrics import calculate_stats


def test_closed_trade_statistics_use_net_results():
    trades = [
        {
            "status": "HIT TARGET",
            "result_pct": 2.0,
            "cost_pct": 0.1,
            "trade_date": "2026-01-01",
            "created_at": "2026-01-01T10:00:00Z",
        },
        {
            "status": "STOPPED",
            "result_pct": -1.1,
            "cost_pct": 0.1,
            "trade_date": "2026-01-02",
            "created_at": "2026-01-02T10:00:00Z",
        },
        {"status": "OPEN", "result_pct": 100.0},
    ]

    stats = calculate_stats(trades)

    assert stats["closed_trades"] == 2
    assert stats["wins"] == 1
    assert stats["win_rate_pct"] == 50.0
    assert stats["average_net_result_pct"] == pytest.approx(0.35)
    assert stats["expectancy_pct"] == pytest.approx(0.35)
    assert stats["max_drawdown_pct"] == pytest.approx(1.2)


def test_no_eligible_closed_trades_have_null_metrics():
    stats = calculate_stats([
        {"status": "OPEN", "result_pct": 1.0},
        {"status": "WATCH", "result_pct": -1.0},
        {"status": "STOPPED", "result_pct": None},
        {"status": "HIT TARGET", "result_pct": "2.0"},
    ])

    assert stats == {
        "closed_trades": 0,
        "wins": 0,
        "win_rate_pct": 0.0,
        "average_net_result_pct": None,
        "expectancy_pct": None,
        "max_drawdown_pct": None,
    }


def test_drawdown_orders_by_trade_date_then_creation_time_and_starts_at_zero():
    trades = [
        {"status": "STOPPED", "result_pct": -3, "cost_pct": 0,
         "trade_date": "2026-01-02", "created_at": "2026-01-02T12:00:00Z"},
        {"status": "STOPPED", "result_pct": -2, "cost_pct": None,
         "trade_date": "2026-01-01", "created_at": "2026-01-01T10:00:00Z"},
        {"status": "HIT TARGET", "result_pct": 4,
         "trade_date": "2026-01-02", "created_at": "2026-01-02T09:00:00Z"},
    ]

    stats = calculate_stats(trades)

    assert stats["max_drawdown_pct"] == pytest.approx(3.0)
    assert stats["average_net_result_pct"] == pytest.approx(-1 / 3)
    assert stats["wins"] == 1


def test_win_requires_positive_net_result():
    trades = [
        {"status": "HIT TARGET", "result_pct": 0.1, "cost_pct": 0.1,
         "trade_date": "2026-01-01", "created_at": "2026-01-01T10:00:00Z"},
        {"status": "HIT TARGET", "result_pct": 0.05, "cost_pct": 0.1,
         "trade_date": "2026-01-02", "created_at": "2026-01-02T10:00:00Z"},
    ]

    stats = calculate_stats(trades)

    assert stats["wins"] == 0
    assert stats["win_rate_pct"] == 0.0


def test_drawdown_orders_timestamps_by_instant_across_timezones():
    trades = [
        {"status": "STOPPED", "result_pct": -3, "cost_pct": 0,
         "trade_date": "2026-01-01", "created_at": "2026-01-02T00:00:00+02:00"},
        {"status": "HIT TARGET", "result_pct": 4, "cost_pct": 0,
         "trade_date": "2026-01-01", "created_at": "2026-01-01T22:30:00Z"},
        {"status": "STOPPED", "result_pct": -2, "cost_pct": 0,
         "trade_date": "2026-01-01", "created_at": "2026-01-01T23:00:00Z"},
    ]

    stats = calculate_stats(trades)

    assert stats["max_drawdown_pct"] == pytest.approx(3.0)


def test_small_positive_decimal_net_result_counts_as_win():
    trades = [
        {"status": "HIT TARGET", "result_pct": Decimal("1.0000000000000001"), "cost_pct": 1.0,
         "trade_date": "2026-01-01", "created_at": "2026-01-01T10:00:00Z"},
    ]

    stats = calculate_stats(trades)

    assert stats["wins"] == 1
    assert stats["win_rate_pct"] == 100.0


def test_negative_trade_cost_is_rejected():
    with pytest.raises(ValueError, match="cost_pct"):
        calculate_stats([{
            "status": "HIT TARGET",
            "result_pct": 1.0,
            "cost_pct": -0.1,
            "trade_date": "2026-01-01",
            "created_at": "2026-01-01T10:00:00Z",
        }])
