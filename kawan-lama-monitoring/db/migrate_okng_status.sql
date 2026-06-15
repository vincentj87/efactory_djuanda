-- ============================================================
-- Migration (2026-06-10): per-type OK/NG + OEE structure, current-status table.
-- Idempotent; run on an EXISTING efactory DB to reach the same end state as
-- db/schema.sql. Stop the collector before applying (it writes the old
-- `production` table, which this migration absorbs into production_counts
-- and then drops).
--   psql "$DATABASE_URL" -f db/migrate_okng_status.sql
-- ============================================================

BEGIN;
SET search_path TO efactory, public;

-- ---------- 1. new tables ----------
CREATE TABLE IF NOT EXISTS machine_status_current (
  machine_id INT PRIMARY KEY REFERENCES machines(id),
  slug       TEXT NOT NULL,
  kind       TEXT NOT NULL,
  status     TEXT NOT NULL DEFAULT 'off' CHECK (status IN ('run','sb','off')),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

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

-- ---------- 2. oee_intervals gains `kind` ----------
ALTER TABLE oee_intervals ADD COLUMN IF NOT EXISTS kind TEXT NOT NULL DEFAULT '';
UPDATE oee_intervals o SET kind = m.kind
FROM machines m WHERE m.id = o.machine_id AND o.kind = '';
CREATE INDEX IF NOT EXISTS idx_oee_kind_ts ON oee_intervals(kind, interval_start DESC);

-- ---------- 3. triggers ----------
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

-- ---------- 4. seed machine_status_current from history (off if none) ----------
INSERT INTO machine_status_current (machine_id, slug, kind, status, updated_at)
SELECT m.id, m.slug, m.kind, COALESCE(s.status, 'off'), COALESCE(s.ts, now())
FROM machines m
LEFT JOIN LATERAL (SELECT status, ts FROM machine_status ms
                   WHERE ms.machine_id = m.id ORDER BY ts DESC LIMIT 1) s ON true
ON CONFLICT (machine_id) DO UPDATE
  SET status = EXCLUDED.status, updated_at = EXCLUDED.updated_at;

-- ---------- 5. absorb old `production` (good/total) into production_counts ----------
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables
             WHERE table_schema = 'efactory' AND table_name = 'production') THEN
    INSERT INTO production_counts (machine_id, ts, ok_count, ng_count, part_no, program)
    SELECT p.machine_id, p.ts,
           GREATEST(COALESCE(p.good, 0), 0),
           GREATEST(COALESCE(p.total, 0) - COALESCE(p.good, 0), 0),
           p.part_no, p.program
    FROM production p
    WHERE NOT EXISTS (SELECT 1 FROM production_counts pc
                      WHERE pc.machine_id = p.machine_id AND pc.ts = p.ts);
    DROP TABLE production;
  END IF;
END $$;

-- ---------- 6. retention now purges production_counts ----------
CREATE OR REPLACE FUNCTION purge_old() RETURNS void AS $$
BEGIN
  DELETE FROM telemetry         WHERE ts < now() - INTERVAL '7 days';
  DELETE FROM machine_status    WHERE ts < now() - INTERVAL '30 days';
  DELETE FROM production_counts WHERE ts < now() - INTERVAL '90 days';
  -- oee_intervals & quality_measurements are kept (small, valuable history).
END; $$ LANGUAGE plpgsql;

-- ---------- 7. views ----------
CREATE OR REPLACE VIEW v_machine_latest AS
SELECT m.*,
       sc.status,
       t.payload,
       GREATEST(COALESCE(sc.updated_at, 'epoch'), COALESCE(t.ts, 'epoch')) AS updated_at
FROM machines m
LEFT JOIN machine_status_current sc ON sc.machine_id = m.id
LEFT JOIN LATERAL (SELECT payload, ts FROM telemetry te
                   WHERE te.machine_id=m.id ORDER BY ts DESC LIMIT 1) t ON true;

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

CREATE OR REPLACE VIEW v_okng_by_kind AS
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

CREATE OR REPLACE VIEW v_oee_latest AS
SELECT DISTINCT ON (o.machine_id)
       o.machine_id, m.slug, o.kind, o.interval_start, o.interval_end,
       o.availability, o.performance, o.quality, o.oee
FROM oee_intervals o
JOIN machines m ON m.id = o.machine_id
ORDER BY o.machine_id, o.interval_start DESC;

CREATE OR REPLACE VIEW v_oee_by_kind AS
SELECT kind,
       COUNT(*)                    AS machines,
       ROUND(AVG(availability), 4) AS availability,
       ROUND(AVG(performance), 4)  AS performance,
       ROUND(AVG(quality), 4)      AS quality,
       ROUND(AVG(oee), 4)          AS oee,
       MAX(interval_start)         AS updated_at
FROM v_oee_latest
GROUP BY kind;

CREATE OR REPLACE VIEW v_status_by_kind AS
SELECT kind,
       COUNT(*)                              AS machines,
       COUNT(*) FILTER (WHERE status='run')  AS run,
       COUNT(*) FILTER (WHERE status='sb')   AS sb,
       COUNT(*) FILTER (WHERE status='off')  AS off,
       MAX(updated_at)                       AS updated_at
FROM machine_status_current
GROUP BY kind;

COMMIT;
