-- ============================================================
-- Migration (2026-06-10): one physical table PER MACHINE.
--
-- Every data table becomes a LIST-partitioned parent keyed on machine_id,
-- with one partition per machine named <table>_<slug>, e.g.
--   efactory.production_counts_gut_feeler
--   efactory.telemetry_mazak_integrex
-- so no machine's rows ever share a table with another machine's. The parent
-- names (efactory.telemetry, efactory.production_counts, ...) still work for
-- cross-machine queries, so the API, collector and views are unaffected.
--
-- Partitions are created automatically when a machine is inserted into
-- efactory.machines (trg_machine_partitions).
--
-- STOP THE COLLECTOR before applying. Run once:
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/migrate_per_machine_tables.sql
-- Re-running aborts safely on the guard below.
-- ============================================================

BEGIN;
SET search_path TO efactory, public;

-- ---------- 0. guard: abort if already partitioned ----------
DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM pg_partitioned_table pt
    JOIN pg_class c ON c.oid = pt.partrelid
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'efactory' AND c.relname = 'telemetry'
  ) THEN
    RAISE EXCEPTION 'efactory tables are already partitioned per machine — nothing to migrate';
  END IF;
END $$;

-- ---------- 1. views go first (they pin the tables by OID) ----------
DROP VIEW IF EXISTS v_machine_latest, v_okng_latest, v_okng_by_kind,
                    v_oee_latest, v_oee_by_kind, v_status_by_kind CASCADE;

-- ---------- 2. park the old tables ----------
ALTER TABLE machine_status       RENAME TO machine_status_old;
ALTER TABLE telemetry            RENAME TO telemetry_old;
ALTER TABLE production_counts    RENAME TO production_counts_old;
ALTER TABLE quality_measurements RENAME TO quality_measurements_old;
ALTER TABLE oee_intervals        RENAME TO oee_intervals_old;

-- free up the schema-wide index/constraint names for the new parents
DROP INDEX IF EXISTS idx_status_machine_ts, idx_telemetry_machine_ts,
                     idx_counts_machine_ts, idx_counts_kind_ts,
                     idx_quality_machine_ts, idx_oee_kind_ts;
ALTER TABLE oee_intervals_old DROP CONSTRAINT IF EXISTS oee_intervals_pkey;

-- ---------- 3. partitioned parents (same shapes as before) ----------
CREATE TABLE machine_status (
  machine_id INT NOT NULL REFERENCES machines(id),
  ts         TIMESTAMPTZ NOT NULL DEFAULT now(),
  status     TEXT NOT NULL CHECK (status IN ('run','sb','off'))
) PARTITION BY LIST (machine_id);

CREATE TABLE telemetry (
  machine_id INT NOT NULL REFERENCES machines(id),
  ts         TIMESTAMPTZ NOT NULL DEFAULT now(),
  payload    JSONB NOT NULL
) PARTITION BY LIST (machine_id);

CREATE TABLE production_counts (
  machine_id  INT  NOT NULL REFERENCES machines(id),
  kind        TEXT NOT NULL DEFAULT '',
  ts          TIMESTAMPTZ NOT NULL DEFAULT now(),
  ok_count    INT NOT NULL DEFAULT 0 CHECK (ok_count >= 0),
  ng_count    INT NOT NULL DEFAULT 0 CHECK (ng_count >= 0),
  total_count INT GENERATED ALWAYS AS (ok_count + ng_count) STORED,
  part_no     TEXT,
  program     TEXT
) PARTITION BY LIST (machine_id);

CREATE TABLE quality_measurements (
  machine_id INT NOT NULL REFERENCES machines(id),
  ts         TIMESTAMPTZ NOT NULL DEFAULT now(),
  feature    TEXT, nominal NUMERIC, actual NUMERIC,
  tol_hi NUMERIC, tol_lo NUMERIC, result TEXT CHECK (result IN ('OK','NG')), part_no TEXT
) PARTITION BY LIST (machine_id);

CREATE TABLE oee_intervals (
  machine_id     INT NOT NULL REFERENCES machines(id),
  kind           TEXT NOT NULL DEFAULT '',
  interval_start TIMESTAMPTZ NOT NULL,
  interval_end   TIMESTAMPTZ NOT NULL,
  availability NUMERIC, performance NUMERIC, quality NUMERIC, oee NUMERIC,
  PRIMARY KEY (machine_id, interval_start)
) PARTITION BY LIST (machine_id);

-- ---------- 4. auto-partitioning: one table per machine, per data table ----------
CREATE OR REPLACE FUNCTION create_machine_partitions(mid INT, slug TEXT) RETURNS void AS $$
DECLARE t TEXT; suffix TEXT;
BEGIN
  suffix := lower(regexp_replace(slug, '[^a-zA-Z0-9]+', '_', 'g'));
  FOREACH t IN ARRAY ARRAY['machine_status','telemetry','production_counts',
                           'quality_measurements','oee_intervals'] LOOP
    EXECUTE format(
      'CREATE TABLE IF NOT EXISTS efactory.%I PARTITION OF efactory.%I FOR VALUES IN (%s)',
      t || '_' || suffix, t, mid
    );
  END LOOP;
END; $$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION ensure_machine_partitions() RETURNS trigger AS $$
BEGIN
  PERFORM efactory.create_machine_partitions(NEW.id, NEW.slug);
  RETURN NEW;
END; $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_machine_partitions ON machines;
CREATE TRIGGER trg_machine_partitions AFTER INSERT ON machines
  FOR EACH ROW EXECUTE FUNCTION ensure_machine_partitions();

-- partitions for the machines that already exist
DO $$
DECLARE m RECORD;
BEGIN
  FOR m IN SELECT id, slug FROM efactory.machines ORDER BY id LOOP
    PERFORM efactory.create_machine_partitions(m.id, m.slug);
  END LOOP;
END $$;

-- safety nets for rows whose machine somehow has no partition yet
CREATE TABLE IF NOT EXISTS machine_status_default       PARTITION OF machine_status       DEFAULT;
CREATE TABLE IF NOT EXISTS telemetry_default            PARTITION OF telemetry            DEFAULT;
CREATE TABLE IF NOT EXISTS production_counts_default    PARTITION OF production_counts    DEFAULT;
CREATE TABLE IF NOT EXISTS quality_measurements_default PARTITION OF quality_measurements DEFAULT;
CREATE TABLE IF NOT EXISTS oee_intervals_default        PARTITION OF oee_intervals        DEFAULT;

-- ---------- 5. indexes on the parents (cascade to every partition) ----------
CREATE INDEX idx_status_machine_ts    ON machine_status(machine_id, ts DESC);
CREATE INDEX idx_telemetry_machine_ts ON telemetry(machine_id, ts DESC);
CREATE INDEX idx_counts_machine_ts    ON production_counts(machine_id, ts DESC);
CREATE INDEX idx_counts_kind_ts       ON production_counts(kind, ts DESC);
CREATE INDEX idx_quality_machine_ts   ON quality_measurements(machine_id, ts DESC);
CREATE INDEX idx_oee_kind_ts          ON oee_intervals(kind, interval_start DESC);

-- ---------- 6. kind-stamping triggers (BEFORE copy, so old rows re-stamp) ----------
DROP TRIGGER IF EXISTS trg_counts_kind ON production_counts;
CREATE TRIGGER trg_counts_kind BEFORE INSERT ON production_counts
  FOR EACH ROW EXECUTE FUNCTION stamp_kind();

DROP TRIGGER IF EXISTS trg_oee_kind ON oee_intervals;
CREATE TRIGGER trg_oee_kind BEFORE INSERT ON oee_intervals
  FOR EACH ROW EXECUTE FUNCTION stamp_kind();

-- ---------- 7. move the data (explicit columns: *_old column order differs,
--              and generated total_count must not be copied) ----------
INSERT INTO machine_status (machine_id, ts, status)
  SELECT machine_id, ts, status FROM machine_status_old;

INSERT INTO telemetry (machine_id, ts, payload)
  SELECT machine_id, ts, payload FROM telemetry_old;

INSERT INTO production_counts (machine_id, kind, ts, ok_count, ng_count, part_no, program)
  SELECT machine_id, kind, ts, ok_count, ng_count, part_no, program FROM production_counts_old;

INSERT INTO quality_measurements (machine_id, ts, feature, nominal, actual, tol_hi, tol_lo, result, part_no)
  SELECT machine_id, ts, feature, nominal, actual, tol_hi, tol_lo, result, part_no FROM quality_measurements_old;

INSERT INTO oee_intervals (machine_id, kind, interval_start, interval_end, availability, performance, quality, oee)
  SELECT machine_id, kind, interval_start, interval_end, availability, performance, quality, oee FROM oee_intervals_old;

DROP TABLE machine_status_old, telemetry_old, production_counts_old,
           quality_measurements_old, oee_intervals_old;

-- ---------- 8. live-push + current-status triggers (AFTER copy, so the bulk
--              insert doesn't fire thousands of NOTIFYs at the API) ----------
DROP TRIGGER IF EXISTS trg_telemetry_notify ON telemetry;
CREATE TRIGGER trg_telemetry_notify AFTER INSERT ON telemetry
  FOR EACH ROW EXECUTE FUNCTION notify_machine_change();

DROP TRIGGER IF EXISTS trg_status_notify ON machine_status;
CREATE TRIGGER trg_status_notify AFTER INSERT ON machine_status
  FOR EACH ROW EXECUTE FUNCTION notify_machine_change();

DROP TRIGGER IF EXISTS trg_status_current ON machine_status;
CREATE TRIGGER trg_status_current AFTER INSERT ON machine_status
  FOR EACH ROW EXECUTE FUNCTION sync_status_current();

-- machine_status_current was untouched, but reseed it from history anyway
INSERT INTO machine_status_current (machine_id, slug, kind, status, updated_at)
SELECT m.id, m.slug, m.kind, COALESCE(s.status, 'off'), COALESCE(s.ts, now())
FROM machines m
LEFT JOIN LATERAL (SELECT status, ts FROM machine_status ms
                   WHERE ms.machine_id = m.id ORDER BY ts DESC LIMIT 1) s ON true
ON CONFLICT (machine_id) DO UPDATE
  SET status = EXCLUDED.status, updated_at = EXCLUDED.updated_at;

-- ---------- 9. views back (same definitions as before) ----------
CREATE VIEW v_machine_latest AS
SELECT m.*,
       sc.status,
       t.payload,
       GREATEST(COALESCE(sc.updated_at, 'epoch'), COALESCE(t.ts, 'epoch')) AS updated_at
FROM machines m
LEFT JOIN machine_status_current sc ON sc.machine_id = m.id
LEFT JOIN LATERAL (SELECT payload, ts FROM telemetry te
                   WHERE te.machine_id=m.id ORDER BY ts DESC LIMIT 1) t ON true;

CREATE VIEW v_okng_latest AS
SELECT DISTINCT ON (pc.machine_id)
       pc.machine_id, m.slug, m.name, pc.kind, pc.ts,
       pc.ok_count, pc.ng_count, pc.total_count,
       CASE WHEN pc.total_count > 0
            THEN ROUND(pc.ok_count::numeric / pc.total_count, 4) END AS yield,
       pc.part_no, pc.program
FROM production_counts pc
JOIN machines m ON m.id = pc.machine_id
ORDER BY pc.machine_id, pc.ts DESC;

CREATE VIEW v_okng_by_kind AS
SELECT kind,
       COUNT(*)         AS machines,
       SUM(ok_count)    AS ok_count,
       SUM(ng_count)    AS ng_count,
       SUM(total_count) AS total_count,
       CASE WHEN SUM(total_count) > 0
            THEN ROUND(SUM(ok_count)::numeric / SUM(total_count), 4) END AS yield,
       MAX(ts)          AS updated_at
FROM v_okng_latest
GROUP BY kind;

CREATE VIEW v_oee_latest AS
SELECT DISTINCT ON (o.machine_id)
       o.machine_id, m.slug, o.kind, o.interval_start, o.interval_end,
       o.availability, o.performance, o.quality, o.oee
FROM oee_intervals o
JOIN machines m ON m.id = o.machine_id
ORDER BY o.machine_id, o.interval_start DESC;

CREATE VIEW v_oee_by_kind AS
SELECT kind,
       COUNT(*)                    AS machines,
       ROUND(AVG(availability), 4) AS availability,
       ROUND(AVG(performance), 4)  AS performance,
       ROUND(AVG(quality), 4)      AS quality,
       ROUND(AVG(oee), 4)          AS oee,
       MAX(interval_start)         AS updated_at
FROM v_oee_latest
GROUP BY kind;

CREATE VIEW v_status_by_kind AS
SELECT kind,
       COUNT(*)                              AS machines,
       COUNT(*) FILTER (WHERE status='run')  AS run,
       COUNT(*) FILTER (WHERE status='sb')   AS sb,
       COUNT(*) FILTER (WHERE status='off')  AS off,
       MAX(updated_at)                       AS updated_at
FROM machine_status_current
GROUP BY kind;

COMMIT;
