# Paper Strategy Pipeline Design

## Goal and safety boundary

Add a token-protected strategy research pipeline to Hercules OS. It stores ideas,
paper trades, and vetoes; calculates paper performance; and gates promotion through
the existing human approval flow. The pipeline must not place, route, or simulate
orders on a broker, exchange, or prop firm. The Stampede rules check is a local
replay of recorded paper trades, not a connection to the firm.

## Components and data

- `backend/sql/001_strategies.sql` defines `strategies`, `paper_trades`, and
  `veto_log`, enables RLS, and deliberately creates no public policies. The SQL
  is delivered for manual execution; the application does not migrate the database.
- A strategy API module owns service-role PostgREST access and the
  `/api/strategies`, `/api/paper-trades`, and `/api/veto-log` endpoints. All
  endpoints use Hercules' existing `X-Hercules-Token` dependency.
- `GET /api/strategies/{id}/stats` returns the closed-trade count, win rate,
  average net result, maximum drawdown, and expectancy. The protected
  `GET /api/strategies/{id}/prop-check` returns the local prop-rule replay.
- Strategy stats consider only `HIT TARGET` and `STOPPED` trades closed. Per-trade
  net result is `result_pct - cost_pct`. Expectancy and average result are the
  mean net percentage result; maximum drawdown is the largest peak-to-trough drop
  on the cumulative net-result curve.
- Promotion requires at least 30 closed trades, expectancy after costs greater
  than zero, and maximum drawdown below 6%. The thresholds live in one config
  dictionary. Passing promotion changes status to `pending_approval` and creates
  an approval through `create_approval_record`, which sends the existing ntfy
  approve/reject links. Re-promoting a strategy already in `pending_approval`
  creates a fresh approval, allowing recovery if the prior in-memory approval
  was lost on restart. A strategy-only decision callback sets status to
  `approved` or `rejected`; other approvals retain their existing handling.

## Prop-rule replay

`backend/prop_rules.py` is a pure calculation over closed trades sorted by trade
close date. The configurable fixed risk per trade defaults to 1% of the $10,000
account. An R multiple is derived from the after-cost trade result and the
absolute entry-to-stop distance as a percentage of entry. The replay enforces a
$500 daily-loss cap, grouping realized loss by trade close date, and a $9,000
static account floor. It records when the initial +8% profit target is reached,
resets the phase balance to $10,000, and then records when the second +5% target
is reached. The response includes pass/fail, worst daily loss, worst drawdown,
and the target dates. Only recorded outcomes are replayed.

## Operations, failure behavior, and health

Supabase requests use the dedicated strategy project URL and secret-key configuration,
without falling back to another project's settings.
Missing configuration or PostgREST failures are surfaced as service errors on
API operations without disclosing credentials. `/health` probes all three tables
and exposes a boolean strategy-table availability indicator without exposing
secret values. Existing approvals remain in-memory, so a pending strategy can
receive a fresh approval after restart by calling promote again. Unrelated
integrations and webhook behavior remain unchanged.

## Validation and documentation

Pytest coverage will exercise stats and drawdown edge cases, the promotion
thresholds and no-mutation-on-failure behavior, and prop-rule daily/static limits
and sequential target dates using fake trades. The README will document the new
routes, required existing environment variables, manual SQL setup, and the
paper-only safety boundary.
