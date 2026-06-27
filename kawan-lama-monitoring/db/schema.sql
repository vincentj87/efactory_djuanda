-- ============================================================
-- Kawan Lama — Smart e-Factory · Postgres schema
-- Plain Postgres (no extensions required). Raw telemetry kept 7 days.
-- Run once:  psql "$DATABASE_URL" -f db/schema.sql
-- (Existing DBs: apply db/migrate_okng_status.sql instead — same end state.)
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

-- ---------- status history (one row per status CHANGE) ----------
CREATE TABLE IF NOT EXISTS machine_status (
  machine_id INT NOT NULL REFERENCES machines(id),
  ts         TIMESTAMPTZ NOT NULL DEFAULT now(),
  status     TEXT NOT NULL CHECK (status IN ('run','sb','off'))
);
CREATE INDEX IF NOT EXISTS idx_status_machine_ts ON machine_status(machine_id, ts DESC);

-- ---------- current status (ONE ROW PER MACHINE; floor plan reads this) ----------
-- Maintained automatically by trg_status_current on machine_status, so every
-- writer (mock, MTConnect, external CNC bridge) keeps it in sync for free.
CREATE TABLE IF NOT EXISTS machine_status_current (
  machine_id INT PRIMARY KEY REFERENCES machines(id),
  slug       TEXT NOT NULL,
  kind       TEXT NOT NULL,
  status     TEXT NOT NULL DEFAULT 'off' CHECK (status IN ('run','sb','off')),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------- live NC operation-status (real Mitsubishi CNCs; ONE ROW PER MACHINE) ----------
-- The run/sb/off colour for these machines is written to machine_status as usual;
-- this table additionally records the exact NC state code/text the plant logger
-- reports (0-7: RST/EMG/RDY/AUT/SYN/CRS/BST/HLD) so the detail page can show it.
-- Upserted by collector/status_nc.py. Also created by db/migrate_nc_status.sql.
CREATE TABLE IF NOT EXISTS machine_nc_status (
  machine_id INT PRIMARY KEY REFERENCES machines(id),
  nc_code    INT,
  code       TEXT,
  label      TEXT,
  status     TEXT,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------- telemetry (kind-specific JSONB snapshot; 7-day retention) ----------
CREATE TABLE IF NOT EXISTS telemetry (
  machine_id INT NOT NULL REFERENCES machines(id),
  ts         TIMESTAMPTZ NOT NULL DEFAULT now(),
  payload    JSONB NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_telemetry_machine_ts ON telemetry(machine_id, ts DESC);

-- ---------- production counts (OK/NG for EVERY machine kind) ----------
-- One normalized counts stream instead of kind-specific JSON keys. Convention:
-- rows carry CUMULATIVE "today so far" counts (latest row = current totals);
-- the day reset is the writer's job. `kind` is stamped from machines by
-- trg_counts_kind so per-type queries never need a join and can never drift.
--   cnc: ok=good parts, ng=total-good      cmm:   ok/ng = parts passed/failed
--   press: ok=parts bent                   pack:  ok=units packed, ng=jams
--   robot: ok=cycles                       amr:   ok=missions
CREATE TABLE IF NOT EXISTS production_counts (
  machine_id  INT  NOT NULL REFERENCES machines(id),
  kind        TEXT NOT NULL DEFAULT '',
  ts          TIMESTAMPTZ NOT NULL DEFAULT now(),
  ok_count    INT NOT NULL DEFAULT 0 CHECK (ok_count >= 0),
  ng_count    INT NOT NULL DEFAULT 0 CHECK (ng_count >= 0),
  total_count INT GENERATED ALWAYS AS (ok_count + ng_count) STORED,
  part_no     TEXT,
  program     TEXT
);
CREATE INDEX IF NOT EXISTS idx_counts_machine_ts ON production_counts(machine_id, ts DESC);
CREATE INDEX IF NOT EXISTS idx_counts_kind_ts    ON production_counts(kind, ts DESC);

-- ---------- quality (Mitutoyo CMM OK/NG per feature) ----------
CREATE TABLE IF NOT EXISTS quality_measurements (
  machine_id INT NOT NULL REFERENCES machines(id),
  ts         TIMESTAMPTZ NOT NULL DEFAULT now(),
  feature    TEXT, nominal NUMERIC, actual NUMERIC,
  tol_hi NUMERIC, tol_lo NUMERIC, result TEXT CHECK (result IN ('OK','NG')), part_no TEXT
);
CREATE INDEX IF NOT EXISTS idx_quality_machine_ts ON quality_measurements(machine_id, ts DESC);

-- ---------- OEE intervals (computed ~1/min; kind stamped like counts) ----------
CREATE TABLE IF NOT EXISTS oee_intervals (
  machine_id     INT NOT NULL REFERENCES machines(id),
  kind           TEXT NOT NULL DEFAULT '',
  interval_start TIMESTAMPTZ NOT NULL,
  interval_end   TIMESTAMPTZ NOT NULL,
  availability NUMERIC, performance NUMERIC, quality NUMERIC, oee NUMERIC,
  PRIMARY KEY (machine_id, interval_start)
);
CREATE INDEX IF NOT EXISTS idx_oee_kind_ts ON oee_intervals(kind, interval_start DESC);

-- ---------- energy ----------
CREATE TABLE IF NOT EXISTS energy_readings (
  ts    TIMESTAMPTZ NOT NULL DEFAULT now(),
  scope TEXT NOT NULL CHECK (scope IN ('area','machine')),
  ref   TEXT NOT NULL,                       -- area name or machine slug
  kwh   NUMERIC, kw NUMERIC
);
CREATE INDEX IF NOT EXISTS idx_energy_ref_ts ON energy_readings(ref, ts DESC);

-- ============================================================
-- TRIGGERS
-- ============================================================

-- Stamp `kind` from machines on insert (production_counts + oee_intervals),
-- so writers never pass it and it can never disagree with the machine row.
CREATE OR REPLACE FUNCTION stamp_kind() RETURNS trigger AS $$
BEGIN
  SELECT kind INTO NEW.kind FROM efactory.machines WHERE id = NEW.machine_id;
  RETURN NEW;
END; $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_counts_kind ON production_counts;
CREATE TRIGGER trg_counts_kind BEFORE INSERT ON production_counts
  FOR EACH ROW EXECUTE FUNCTION stamp_kind();

DROP TRIGGER IF EXISTS trg_oee_kind ON oee_intervals;
CREATE TRIGGER trg_oee_kind BEFORE INSERT ON oee_intervals
  FOR EACH ROW EXECUTE FUNCTION stamp_kind();

-- Keep machine_status_current in lockstep with the status history.
CREATE OR REPLACE FUNCTION sync_status_current() RETURNS trigger AS $$
BEGIN
  INSERT INTO efactory.machine_status_current (machine_id, slug, kind, status, updated_at)
  SELECT NEW.machine_id, m.slug, m.kind, NEW.status, NEW.ts
  FROM efactory.machines m WHERE m.id = NEW.machine_id
  ON CONFLICT (machine_id) DO UPDATE
    SET status = EXCLUDED.status, updated_at = EXCLUDED.updated_at;
  RETURN NEW;
END; $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_status_current ON machine_status;
CREATE TRIGGER trg_status_current AFTER INSERT ON machine_status
  FOR EACH ROW EXECUTE FUNCTION sync_status_current();

-- LIVE PUSH: notify the API whenever telemetry/status changes.
-- Fires no matter who writes the row. The API runs: LISTEN telemetry;
-- payload = machine slug.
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
  DELETE FROM telemetry         WHERE ts < now() - INTERVAL '7 days';
  DELETE FROM machine_status    WHERE ts < now() - INTERVAL '30 days';
  DELETE FROM production_counts WHERE ts < now() - INTERVAL '90 days';
  -- oee_intervals & quality_measurements are kept (small, valuable history).
END; $$ LANGUAGE plpgsql;

-- ============================================================
-- VIEWS — the "fetch" layer. One SELECT each, no JSON spelunking.
-- ============================================================

-- Latest live snapshot per machine (status now O(1) via machine_status_current).
CREATE OR REPLACE VIEW v_machine_latest AS
SELECT m.*,
       sc.status,
       t.payload,
       GREATEST(COALESCE(sc.updated_at, 'epoch'), COALESCE(t.ts, 'epoch')) AS updated_at
FROM machines m
LEFT JOIN machine_status_current sc ON sc.machine_id = m.id
LEFT JOIN LATERAL (SELECT payload, ts FROM telemetry te
                   WHERE te.machine_id=m.id ORDER BY ts DESC LIMIT 1) t ON true;

-- Latest OK/NG counts per machine.
CREATE OR REPLACE VIEW v_okng_latest AS
SELECT DISTINCT ON (pc.machine_id)
       pc.machine_id, m.slug, m.name, pc.kind, pc.ts,
       pc.ok_count, pc.ng_count, pc.total_count,
       CASE WHEN pc.total_count > 0
            THEN ROUND(pc.ok_count::numeric / pc.total_count, 4) END AS yield,
       pc.part_no, pc.program
FROM production_counts pc
JOIN machines m ON m.id = pc.machine_id
ORDER BY pc.machine_id, pc.ts DESC;

-- OK/NG rolled up per machine TYPE (one row per kind).
CREATE OR REPLACE VIEW v_okng_by_kind AS
SELECT kind,
       COUNT(*)                       AS machines,
       SUM(ok_count)                  AS ok_count,
       SUM(ng_count)                  AS ng_count,
       SUM(total_count)               AS total_count,
       CASE WHEN SUM(total_count) > 0
            THEN ROUND(SUM(ok_count)::numeric / SUM(total_count), 4) END AS yield,
       MAX(ts)                        AS updated_at
FROM v_okng_latest
GROUP BY kind;

-- Latest OEE interval per machine.
CREATE OR REPLACE VIEW v_oee_latest AS
SELECT DISTINCT ON (o.machine_id)
       o.machine_id, m.slug, o.kind, o.interval_start, o.interval_end,
       o.availability, o.performance, o.quality, o.oee
FROM oee_intervals o
JOIN machines m ON m.id = o.machine_id
ORDER BY o.machine_id, o.interval_start DESC;

-- OEE rolled up per machine TYPE (one row per kind).
CREATE OR REPLACE VIEW v_oee_by_kind AS
SELECT kind,
       COUNT(*)                  AS machines,
       ROUND(AVG(availability), 4) AS availability,
       ROUND(AVG(performance), 4)  AS performance,
       ROUND(AVG(quality), 4)      AS quality,
       ROUND(AVG(oee), 4)          AS oee,
       MAX(interval_start)         AS updated_at
FROM v_oee_latest
GROUP BY kind;

-- Status rolled up per machine TYPE (one row per kind: run/sb/off counts).
CREATE OR REPLACE VIEW v_status_by_kind AS
SELECT kind,
       COUNT(*)                              AS machines,
       COUNT(*) FILTER (WHERE status='run')  AS run,
       COUNT(*) FILTER (WHERE status='sb')   AS sb,
       COUNT(*) FILTER (WHERE status='off')  AS off,
       MAX(updated_at)                       AS updated_at
FROM machine_status_current
GROUP BY kind;
