-- ============================================================
-- Kawan Lama — Smart e-Factory · Postgres schema
-- Plain Postgres (no extensions required). Raw telemetry kept 7 days.
-- Run once:  psql "$DATABASE_URL" -f db/schema.sql
-- ============================================================

CREATE SCHEMA IF NOT EXISTS efactory;
SET search_path TO efactory, public;

-- ---------- machines ----------
CREATE TABLE IF NOT EXISTS machines (
  id      SERIAL PRIMARY KEY,
  slug    TEXT UNIQUE NOT NULL,
  name    TEXT NOT NULL,
  type    TEXT NOT NULL,
  kind    TEXT NOT NULL CHECK (kind IN ('cnc','cmm','robot','press','pack','amr')),
  zone    TEXT,
  vendor  TEXT,
  source  TEXT DEFAULT 'external',          -- 'external' (CNC) | 'mtconnect' | 'mock'
  config  JSONB DEFAULT '{}'::jsonb          -- planned_time, ideal_cycle_time, endpoint, etc.
);

-- ---------- status (history; current = latest per machine) ----------
CREATE TABLE IF NOT EXISTS machine_status (
  machine_id INT NOT NULL REFERENCES machines(id),
  ts         TIMESTAMPTZ NOT NULL DEFAULT now(),
  status     TEXT NOT NULL CHECK (status IN ('run','sb','off'))
);
CREATE INDEX IF NOT EXISTS idx_status_machine_ts ON machine_status(machine_id, ts DESC);

-- ---------- telemetry (kind-specific JSONB snapshot; 7-day retention) ----------
CREATE TABLE IF NOT EXISTS telemetry (
  machine_id INT NOT NULL REFERENCES machines(id),
  ts         TIMESTAMPTZ NOT NULL DEFAULT now(),
  payload    JSONB NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_telemetry_machine_ts ON telemetry(machine_id, ts DESC);

-- ---------- production (CNC good/total) ----------
CREATE TABLE IF NOT EXISTS production (
  machine_id INT NOT NULL REFERENCES machines(id),
  ts         TIMESTAMPTZ NOT NULL DEFAULT now(),
  good       INT, total INT, part_no TEXT, program TEXT
);
CREATE INDEX IF NOT EXISTS idx_production_machine_ts ON production(machine_id, ts DESC);

-- ---------- quality (Mitutoyo CMM OK/NG per feature) ----------
CREATE TABLE IF NOT EXISTS quality_measurements (
  machine_id INT NOT NULL REFERENCES machines(id),
  ts         TIMESTAMPTZ NOT NULL DEFAULT now(),
  feature    TEXT, nominal NUMERIC, actual NUMERIC,
  tol_hi NUMERIC, tol_lo NUMERIC, result TEXT CHECK (result IN ('OK','NG')), part_no TEXT
);
CREATE INDEX IF NOT EXISTS idx_quality_machine_ts ON quality_measurements(machine_id, ts DESC);

-- ---------- OEE intervals (computed ~1/min) ----------
CREATE TABLE IF NOT EXISTS oee_intervals (
  machine_id     INT NOT NULL REFERENCES machines(id),
  interval_start TIMESTAMPTZ NOT NULL,
  interval_end   TIMESTAMPTZ NOT NULL,
  availability NUMERIC, performance NUMERIC, quality NUMERIC, oee NUMERIC,
  PRIMARY KEY (machine_id, interval_start)
);

-- ---------- energy ----------
CREATE TABLE IF NOT EXISTS energy_readings (
  ts    TIMESTAMPTZ NOT NULL DEFAULT now(),
  scope TEXT NOT NULL CHECK (scope IN ('area','machine')),
  ref   TEXT NOT NULL,                       -- area name or machine slug
  kwh   NUMERIC, kw NUMERIC
);
CREATE INDEX IF NOT EXISTS idx_energy_ref_ts ON energy_readings(ref, ts DESC);

-- ============================================================
-- LIVE PUSH: notify the API whenever telemetry/status changes.
-- Fires no matter who writes the row (external CNC collector,
-- our MTConnect collector, or a mapping view's base table).
-- The API runs: LISTEN telemetry;  payload = machine slug.
-- ============================================================
CREATE OR REPLACE FUNCTION notify_machine_change() RETURNS trigger AS $$
DECLARE s TEXT;
BEGIN
  SELECT slug INTO s FROM machines WHERE id = NEW.machine_id;
  IF s IS NOT NULL THEN PERFORM pg_notify('telemetry', s); END IF;
  RETURN NEW;
END; $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_telemetry_notify ON telemetry;
CREATE TRIGGER trg_telemetry_notify AFTER INSERT ON telemetry
  FOR EACH ROW EXECUTE FUNCTION notify_machine_change();

DROP TRIGGER IF EXISTS trg_status_notify ON machine_status;
CREATE TRIGGER trg_status_notify AFTER INSERT ON machine_status
  FOR EACH ROW EXECUTE FUNCTION notify_machine_change();

-- ============================================================
-- RETENTION: keep raw telemetry 7 days. Cron this (see run.sh notes):
--   psql "$DATABASE_URL" -c "SELECT efactory.purge_old();"
-- ============================================================
CREATE OR REPLACE FUNCTION purge_old() RETURNS void AS $$
BEGIN
  DELETE FROM telemetry      WHERE ts < now() - INTERVAL '7 days';
  DELETE FROM machine_status WHERE ts < now() - INTERVAL '30 days';
  DELETE FROM production     WHERE ts < now() - INTERVAL '90 days';
  -- oee_intervals & quality_measurements are kept (small, valuable history).
END; $$ LANGUAGE plpgsql;

-- ---------- latest-snapshot helper view ----------
CREATE OR REPLACE VIEW v_machine_latest AS
SELECT m.*,
       st.status,
       t.payload,
       GREATEST(COALESCE(st.ts, 'epoch'), COALESCE(t.ts, 'epoch')) AS updated_at
FROM machines m
LEFT JOIN LATERAL (SELECT status, ts FROM machine_status s
                   WHERE s.machine_id=m.id ORDER BY ts DESC LIMIT 1) st ON true
LEFT JOIN LATERAL (SELECT payload, ts FROM telemetry te
                   WHERE te.machine_id=m.id ORDER BY ts DESC LIMIT 1) t ON true;
