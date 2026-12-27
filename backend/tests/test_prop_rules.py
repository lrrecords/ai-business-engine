from datetime import date
from decimal import Decimal

import pytest

from prop_rules import evaluate_prop_rules


def trade(result, day="2026-01-01", created_at=None, **changes):
    return {
        "status": "HIT TARGET" if isinstance(result, (int, float)) and result > 0 else "STOPPED",
        "result_pct": result,
        "entry": 100,
        "stop": 95,
        "cost_pct": 0,
        "trade_date": day,
        "created_at": created_at or f"{day}T12:00:00Z",
        **changes,
    }


def test_r_conversion_costs_and_fixed_dollar_risk():
    results = evaluate_prop_rules([
        trade(-5, "2026-01-01"),
        trade(10, "2026-01-02"),
        trade(-5, "2026-01-03", cost_pct=5),
    ])

    assert results["worst_daily_loss_pct"] == pytest.approx(2)
    assert results["worst_drawdown_pct"] == pytest.approx(200 / 10100 * 100)
    assert not results["passed"]


def test_daily_losses_are_net_grouped_by_trade_date():
    same_day = evaluate_prop_rules([trade(-15), trade(-15)])
    separate_days = evaluate_prop_rules([
        trade(-15, "2026-01-01"), trade(-15, "2026-01-02")
    ])
    offset_by_win = evaluate_prop_rules([trade(-30), trade(10)])

    assert same_day["worst_daily_loss_pct"] == 6
    assert any("daily" in reason.lower() for reason in same_day["breach_reasons"])
    assert separate_days["worst_daily_loss_pct"] == 3
    assert not separate_days["breach_reasons"]
    assert offset_by_win["worst_daily_loss_pct"] == 4
    assert not offset_by_win["breach_reasons"]


def test_daily_limit_is_strictly_greater_than_five_percent():
    assert not evaluate_prop_rules([trade(-25)])["breach_reasons"]
    assert evaluate_prop_rules([trade(-25.01)])["breach_reasons"]


def test_static_floor_is_breached_only_below_nine_thousand():
    at_floor = [trade(-25, "2026-01-01"), trade(-25, "2026-01-02")]
    below_floor = at_floor + [trade(-0.1, "2026-01-03")]

    assert not evaluate_prop_rules(at_floor)["breach_reasons"]
    assert any("static" in reason.lower() for reason in evaluate_prop_rules(below_floor)["breach_reasons"])


def test_targets_reset_equity_on_next_trade_and_dates_are_iso():
    trades = [
        trade(40, "2026-01-01"),
        trade(20, "2026-01-02"),
        trade(5, "2026-01-03"),
    ]
    before_second_target = evaluate_prop_rules(trades[:2])
    complete = evaluate_prop_rules(trades)

    assert before_second_target["phase_one_target_date"] == "2026-01-01"
    assert before_second_target["phase_two_target_date"] is None
    assert not before_second_target["passed"]
    assert complete["phase_two_target_date"] == "2026-01-03"
    assert complete["passed"]
    assert not complete["breach_reasons"]


def test_phase_reset_resets_peak_and_replay_continues_after_targets():
    result = evaluate_prop_rules([
        trade(40, "2026-01-01"),
        trade(-5, "2026-01-02"),
        trade(30, "2026-01-03"),
        trade(-10, "2026-01-04"),
    ])

    assert result["phase_two_target_date"] == "2026-01-03"
    assert result["worst_drawdown_pct"] == pytest.approx(200 / 10500 * 100)
    assert result["passed"]


def test_breached_rules_cannot_pass_even_after_both_targets():
    result = evaluate_prop_rules([
        trade(-30, "2026-01-01"),
        trade(70, "2026-01-02"),
        trade(25, "2026-01-03"),
    ])
    assert result["phase_one_target_date"] == "2026-01-02"
    assert result["phase_two_target_date"] == "2026-01-03"
    assert result["breach_reasons"]
    assert not result["passed"]


def test_creation_time_order_uses_actual_instant():
    result = evaluate_prop_rules([
        trade(40, created_at="2026-01-01T22:30:00Z"),
        trade(-10, created_at="2026-01-02T00:00:00+02:00"),
        trade(5, "2026-01-02"),
    ])
    assert result["phase_one_target_date"] is None
    assert result["worst_drawdown_pct"] == 2


def test_configured_risk_and_date_objects():
    result = evaluate_prop_rules([trade(-5, trade_date=date(2026, 1, 1))], 2)
    assert result["worst_daily_loss_pct"] == 2
    assert result["worst_drawdown_pct"] == 2


def test_open_and_null_result_trades_are_ignored():
    result = evaluate_prop_rules([
        {"status": "OPEN", "result_pct": "bad"},
        {"status": "STOPPED", "result_pct": None},
    ])
    assert result == {
        "passed": False,
        "worst_daily_loss_pct": 0,
        "worst_drawdown_pct": 0,
        "phase_one_target_date": None,
        "phase_two_target_date": None,
        "breach_reasons": [],
    }


@pytest.mark.parametrize("field,value", [
    ("entry", 0), ("entry", -1), ("stop", 100), ("entry", "100"),
    ("entry", float("inf")), ("stop", float("nan")), ("result_pct", "1"),
    ("result_pct", float("inf")), ("cost_pct", "0.1"),
    ("cost_pct", float("-inf")), ("cost_pct", True), ("cost_pct", -0.1),
])
def test_invalid_closed_trade_values_are_rejected(field, value):
    with pytest.raises(ValueError, match=field):
        evaluate_prop_rules([trade(-5, **{field: value})])


@pytest.mark.parametrize("risk", [0, -1, float("nan"), float("inf"), "1", True])
def test_invalid_risk_is_rejected(risk):
    with pytest.raises(ValueError, match="risk_per_trade_pct"):
        evaluate_prop_rules([], risk)


def test_decimal_inputs_and_null_cost_are_supported():
    result = evaluate_prop_rules([trade(Decimal("-5"), entry=Decimal("100"),
                                       stop=Decimal("95"), cost_pct=None)])
    assert result["worst_daily_loss_pct"] == 1
