-- Manual setup only. RLS is enabled without public policies.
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
  cost_pct numeric DEFAULT 0.1 CHECK (cost_pct IS NULL OR cost_pct >= 0),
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
