# Paper Strategy Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a protected, Supabase-backed strategy and paper-trade pipeline with performance gates, ntfy human approval, and a local Stampede rules replay.

**Architecture:** Add a pure `prop_rules.py` evaluator and a `strategy_api.py` router that uses the existing Supabase service-role settings and lazy Hercules access for auth/approvals. Register the router and a strategy-only decision callback in `hercules_os.py`; keep all order execution out of scope.

**Tech Stack:** Python 3.12-compatible syntax, FastAPI, Pydantic v2, httpx PostgREST calls, pytest, Supabase SQL.

---

### Task 1: Add schema and pure metric calculations

**Files:**
- Create: `backend/sql/001_strategies.sql`
- Create: `backend/strategy_metrics.py`
- Test: `backend/tests/test_strategy_metrics.py`

- [ ] **Step 1: Write failing tests for closed-trade statistics**

Create tests for a closed winner with `result_pct=2.0, cost_pct=0.1`, a stopped loss with `result_pct=-1.1, cost_pct=0.1`, and an open trade. Assert closed count `2`, wins `1`, win rate `50.0`, mean net result `0.35`, expectancy `0.35`, and drawdown `1.2`. Also assert no closed trades returns zero count, zero win rate, and null averages/expectancy/drawdown.

- [ ] **Step 2: Run the focused test and verify it fails**

Run from `backend`: `pytest tests/test_strategy_metrics.py -q`
Expected: FAIL because `strategy_metrics` does not exist.

- [ ] **Step 3: Implement typed pure statistics helpers**

Add `CLOSED_STATUSES = {"HIT TARGET", "STOPPED"}` and `calculate_stats(trades: list[dict]) -> dict`. Use closed trades with numeric `result_pct`, compute `net = result_pct - (cost_pct or 0)`, count positive net values as wins, and calculate average/expectancy as the arithmetic mean. Sort by `trade_date`, then `created_at`, before building the cumulative net-result curve; initialize its peak at zero and return the largest peak-minus-current drawdown in percentage points. Return null for mean/expectancy/drawdown when there are no eligible closed results.

- [ ] **Step 4: Add the manual SQL schema**

Create exactly these tables, with `gen_random_uuid()` primary keys and `now()` timestamps:

```sql
CREATE TABLE strategies (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text UNIQUE NOT NULL,
  description text,
  rules jsonb,
  status text NOT NULL DEFAULT 'idea'
    CHECK (status IN ('idea','paper','pending_approval','approved','rejected','retired')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE paper_trades (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  strategy_id uuid NOT NULL REFERENCES strategies(id),
  trade_date date NOT NULL,
  ticker text NOT NULL,
  direction text NOT NULL CHECK (direction IN ('LONG','SHORT')),
  entry numeric NOT NULL,
  stop numeric NOT NULL,
  target numeric NOT NULL,
  status text NOT NULL CHECK (status IN ('OPEN','HIT TARGET','STOPPED','WATCH')),
  result_pct numeric,
  cost_pct numeric DEFAULT 0.1,
  notes text,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE veto_log (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  trade_date date NOT NULL,
  ticker text NOT NULL,
  direction text NOT NULL,
  seat text NOT NULL,
  reason text NOT NULL,
  strategy_id uuid REFERENCES strategies(id),
  created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE strategies ENABLE ROW LEVEL SECURITY;
ALTER TABLE paper_trades ENABLE ROW LEVEL SECURITY;
ALTER TABLE veto_log ENABLE ROW LEVEL SECURITY;
CREATE FUNCTION set_strategies_updated_at() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$;
CREATE TRIGGER strategies_updated_at
BEFORE UPDATE ON strategies
FOR EACH ROW EXECUTE FUNCTION set_strategies_updated_at();
```

This SQL is manual setup only; create no RLS policies and do not execute SQL from application code.

- [ ] **Step 5: Run the focused test**

Run from `backend`: `pytest tests/test_strategy_metrics.py -q`
Expected: PASS.

### Task 2: Implement the fixed-risk prop replay

**Files:**
- Create: `backend/prop_rules.py`
- Test: `backend/tests/test_prop_rules.py`

- [ ] **Step 1: Write failing tests for fixed-risk conversion and close-date grouping**

Use fake trades with `entry=100`, `stop=95`, `cost_pct=0`, and `result_pct=-5.0` / `+10.0`; assert they map to -1R and +2R. Set a module/config risk default of `1.0` account percent and assert those outcomes apply -1% and +2% to the $10,000 phase balance. Add two losses on one `trade_date` whose grouped loss breaches 5%, and trades on separate dates whose daily loss does not breach.

- [ ] **Step 2: Run the focused test and verify it fails**

Run from `backend`: `pytest tests/test_prop_rules.py -q`
Expected: FAIL because `prop_rules` does not exist.

- [ ] **Step 3: Implement deterministic replay**

Provide `evaluate_prop_rules(trades: list[dict], risk_per_trade_pct: float = 1.0) -> dict`. Filter to `HIT TARGET` / `STOPPED` trades with results, sort by `trade_date`, and calculate each R as `(result_pct - cost_pct) / (abs(entry - stop) / entry * 100)`. Reject nonpositive entry, zero stop distance, non-finite result, or nonpositive risk config as invalid input. Apply each R to a fixed dollar risk of `$10,000 * risk_per_trade_pct / 100`; group resulting dollars by trade close date for the `$500` daily cap. Track the account curve against a `$9,000` static floor and its peak-to-trough drawdown. Record the day the first phase reaches `$10,800`, restart phase two at `$10,000`, then record when it reaches `$10,500`. Return `passed`, `worst_daily_loss_pct`, `worst_drawdown_pct`, `phase_one_target_date`, `phase_two_target_date`, and breach reasons. Mark passed only when there are no daily/static breaches and both phase targets were reached. Do not integrate a broker or prop-firm API.

- [ ] **Step 4: Test boundaries and target resets**

Assert a daily loss of exactly 5% does not breach, a greater loss does; an account below $9,000 breaches; and a phase-one target resets the starting equity before phase two. Assert dates are ISO `YYYY-MM-DD` strings and missing target dates are null.

- [ ] **Step 5: Run the focused test**

Run from `backend`: `pytest tests/test_prop_rules.py -q`
Expected: PASS.

### Task 3: Add Supabase-backed strategy routes

**Files:**
- Create: `backend/strategy_api.py`
- Modify: `backend/hercules_os.py`
- Test: `backend/tests/test_strategy_api.py`

- [ ] **Step 1: Write route tests with a mocked PostgREST client**

Create a `TestClient` fixture that sets `HERCULES_TOKEN` and monkeypatches the strategy module's async PostgREST request helper. Assert missing token returns 401. Cover strategy list/create/get, paper-trade list/create/patch, veto-log create/list with `since`, stats output, and prop-check output. Assert closing a trade requires a result percentage, unknown IDs return 404, and no response includes service-role credential data.

- [ ] **Step 2: Run route tests and verify they fail**

Run from `backend`: `pytest tests/test_strategy_api.py -q`
Expected: FAIL because the router and endpoints are not registered.

- [ ] **Step 3: Implement service-role PostgREST access**

In `strategy_api.py`, define an `APIRouter`, a lazy `_hos()` import, and a `require_strategy_token` dependency that delegates to `hercules_os.require_token`. Read `STRATEGY_SUPABASE_URL` and `STRATEGY_SUPABASE_SECRET_KEY` from the backend environment without falling back to other projects' settings. Implement one async request helper for `/rest/v1/{table}` using an `apikey` header and a bearer header only for JWT-shaped keys; omit secrets from errors and return HTTP 503 for missing settings or upstream connection failure and HTTP 502 for non-success PostgREST responses. Never log request headers.

- [ ] **Step 4: Add protected CRUD, stats, and replay endpoints**

Add `GET/POST /api/strategies`, `GET /api/strategies/{strategy_id}`, `GET/POST /api/paper-trades`, `PATCH /api/paper-trades/{trade_id}`, `POST /api/veto-log`, `GET /api/veto-log?since=...`, `GET /api/strategies/{strategy_id}/stats`, and `GET /api/strategies/{strategy_id}/prop-check`. Validate `since` as an ISO date. PATCH accepts only status and result percentage, merges supplied values with the stored trade, and requires a result percentage for `HIT TARGET` or `STOPPED`. Use `strategy_metrics.calculate_stats` and `prop_rules.evaluate_prop_rules` for calculations.

- [ ] **Step 5: Register router and permit PATCH in CORS**

In `hercules_os.py`, include the strategy router and add `PATCH` to the existing CORS `allow_methods`. Do not change existing approval outcomes.

- [ ] **Step 6: Run route tests**

Run from `backend`: `pytest tests/test_strategy_api.py -q`
Expected: PASS.

### Task 4: Add promotion and decision lifecycle

**Files:**
- Modify: `backend/strategy_api.py`
- Modify: `backend/hercules_os.py`
- Test: `backend/tests/test_strategy_api.py`

- [ ] **Step 1: Add failing promotion tests**

Test a strategy below 30 closed trades, a strategy with zero/negative expectancy, and a strategy with drawdown at or above 6%; assert each receives failure reasons and no status update or approval creation. Test a passing strategy creates exactly one approval and changes status to `pending_approval`. Test a pending strategy can be promoted again to create a fresh approval. Test approve and reject actions update the strategy status to `approved` and `rejected`.

- [ ] **Step 2: Run only promotion tests and verify they fail**

Run from `backend`: `pytest tests/test_strategy_api.py -k promote -q`
Expected: FAIL because promotion and callbacks are absent.

- [ ] **Step 3: Define promotion thresholds in one config dictionary**

Add a single `PROMOTION_CONFIG` containing `min_closed_trades: 30`, `min_expectancy_pct: 0.0`, and `max_drawdown_pct: 6.0`. Promotion passes only for count `>= 30`, expectancy `> 0`, and drawdown `< 6.0`. Missing/invalid stats must fail closed without updating the strategy.

- [ ] **Step 4: Create approvals only after all promotion checks pass**

Implement `POST /api/strategies/{strategy_id}/promote`. On failure, return the computed stats and all unmet reasons without a database update or approval creation. On success, update status to `pending_approval`, then call `hercules_os.create_approval_record` with a clear paper-strategy title, strategy ID in its internal action payload, and a detail string showing the gate metrics. Repeated calls for a pending strategy must create a new approval.

- [ ] **Step 5: Add isolated decision callback dispatch**

Add an action-type keyed decision-handler registry in `hercules_os.py`. Invoke it only when an approval's internal action type has a registered decision handler; leave all existing approval actions and behavior unchanged. Register the strategy callback from `strategy_api.py`; it updates the referenced strategy status to `approved` or `rejected` through the same service-role helper. Surface update failures without including credential values.

- [ ] **Step 6: Run promotion and existing approval tests**

Run from `backend`: `pytest tests/test_strategy_api.py -q`
Expected: PASS, including unchanged Hercules approval tests.

### Task 5: Health, documentation, and full verification

**Files:**
- Modify: `backend/hercules_os.py`
- Modify: `README.md`
- Test: `backend/tests/test_strategy_api.py`

- [ ] **Step 1: Test Supabase table health probing**

Mock successful table probes and assert `/health` includes `integrations.strategies: true`. Mock missing configuration and a failed probe and assert false without returning any key or URL values.

- [ ] **Step 2: Implement health probe**

Make `/health` await a bounded service-role `GET /rest/v1/{table}?select=id&limit=0` for each of `strategies`, `paper_trades`, and `veto_log`. Return true only if all three are reachable; keep all existing health keys unchanged.

- [ ] **Step 3: Document setup, safety, and endpoint contracts**

Update the README with the manual SQL execution path, required variables (`HERCULES_TOKEN`, `STRATEGY_SUPABASE_URL`, `STRATEGY_SUPABASE_SECRET_KEY`), all new routes and methods, promotion thresholds, prop-check's local replay semantics, configurable 1% default risk, and the explicit paper-only/no-live-orders boundary.

- [ ] **Step 4: Run all backend tests**

Run from `backend`: `pytest -q`
Expected: PASS, including the backend suite and new metric, prop, API, promotion, and health tests.

- [ ] **Step 5: Review the final change set**

Run from the repository root: `git diff --check; git status --short`
Expected: no whitespace errors; only the SQL, strategy modules, tests, API/README changes, and already-present unrelated untracked files.
