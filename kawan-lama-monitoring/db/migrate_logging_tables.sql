-- ============================================================
-- Migration (2026-06-10): native Mitsubishi-logger style tables.
--
-- The real plant logger lands raw CNC data in wide per-machine tables in
-- `public` — see public.loggingtable_vmc1160 / public.loggingtable_vmx1020:
-- one row per sample, a "TIME" timestamp(6) column, and machine-prefixed
-- signal columns like VMX1020_PrgMain_1 or VMC1160_CYCLE_1, with OEE in a
-- sibling table (public.oee_vmc1160). This migration gives every dashboard
-- CNC machine — and the Mitutoyo CMM, whose data arrives via MTConnect —
-- the same footprint:
--
--   public.loggingtable_<slug>   raw signal log, native column naming
--   public.oee_<slug>            per-minute OEE (CNC only, like oee_vmc1160)
--
-- Tables are created automatically when a machine is inserted into
-- efactory.machines (trg_machine_logging). The efactory schema (telemetry,
-- production_counts, views) is unchanged — it remains the dashboard's
-- serving layer; these tables are the raw landing zone in the same format
-- the real logger uses, so swapping mock → real data needs no schema work.
--
-- Idempotent — safe to re-run, and safe to run right after db/schema.sql
-- on a fresh DB. Run once:
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/migrate_logging_tables.sql
-- ============================================================

BEGIN;

-- ---------- 1. table factory ----------
-- Naming: table  loggingtable_<slug, non-alnum → '_'>   e.g. loggingtable_mazak_vcn530
--         prefix <slug, upper, non-alnum dropped>       e.g. MAZAKVCN530_SpindelSpeed_1
-- Signal set is the union of the two real reference tables:
--   vmx1020: PrgMain, TIME, DATE, SpindelSpeed     vmc1160: CYCLE, AUTO_OP, CUTTING, POWER_ON
-- (counters are varchar "H:MM:SS" exactly as the real logger writes them).
CREATE OR REPLACE FUNCTION public.create_logging_tables(p_slug TEXT, p_kind TEXT)
RETURNS void AS $$
DECLARE
  sfx TEXT := lower(regexp_replace(p_slug, '[^a-zA-Z0-9]+', '_', 'g'));
  pfx TEXT := upper(regexp_replace(p_slug, '[^a-zA-Z0-9]', '', 'g'));
  tbl TEXT := 'loggingtable_' || sfx;
BEGIN
  IF p_kind = 'cnc' THEN
    EXECUTE format(
      'CREATE TABLE IF NOT EXISTS public.%I (
         "TIME" timestamp(6) NOT NULL,
         %I varchar(128),
         %I varchar(128),
         %I varchar(128),
         %I integer,
         %I varchar(128),
         %I varchar(128),
         %I varchar(128),
         %I varchar(128)
       )',
      tbl,
      pfx || '_PrgMain_1',      -- main program name        (vmx1020 style)
      pfx || '_TIME_1',         -- controller clock HH:MM:SS
      pfx || '_DATE_1',         -- controller date YYYY.MM.DD
      pfx || '_SpindelSpeed_1', -- spindle rpm (sic, matches real column)
      pfx || '_CYCLE_1',        -- cumulative cycle time     (vmc1160 style)
      pfx || '_AUTO_OP_1',      -- cumulative auto-op time
      pfx || '_CUTTING_1',      -- cumulative cutting time
      pfx || '_POWER_ON_1'      -- cumulative power-on time
    );
    -- per-minute OEE sibling, same shape as public.oee_vmc1160
    EXECUTE format(
      'CREATE TABLE IF NOT EXISTS public.%I (
         time         timestamp NOT NULL PRIMARY KEY,
         availability numeric(10,4),
         performance  numeric(10,4),
         quality      numeric(10,4),
         oee          numeric(10,4)
       )',
      'oee_' || sfx
    );
  ELSIF p_kind = 'cmm' THEN
    -- One column per MTConnect /current data item the Mitutoyo agent
    -- actually publishes (see collector/adapters/sample_mtconnect.xml).
    EXECUTE format(
      'CREATE TABLE IF NOT EXISTS public.%I (
         "TIME" timestamp(6) NOT NULL,
         %I varchar(128),
         %I varchar(128),
         %I varchar(128),
         %I varchar(128),
         %I varchar(128),
         %I varchar(128),
         %I numeric(12,4),
         %I integer,
         %I integer,
         %I integer,
         %I numeric(10,4),
         %I varchar(128),
         %I varchar(128),
         %I varchar(256)
       )',
      tbl,
      pfx || '_EXECUTION_1',    -- Execution            (ACTIVE / READY / …)
      pfx || '_MODE_1',         -- ControllerMode        (AUTOMATIC / MANUAL)
      pfx || '_FUNCMODE_1',     -- FunctionalMode        (PRODUCTION / …)
      pfx || '_PROGRAM_1',      -- Program               (part program name)
      pfx || '_PART_1',         -- PartKindId PART_NAME
      pfx || '_SERIAL_1',       -- PartUniqueId SERIAL_NUMBER
      pfx || '_TEMPERATURE_1',  -- Temperature ACTUAL °C
      pfx || '_CHAR_ALL_1',     -- PartCount ALL  — characteristics measured
      pfx || '_CHAR_GOOD_1',    -- PartCount GOOD — in tolerance
      pfx || '_CHAR_BAD_1',     -- PartCount BAD  — out of tolerance
      pfx || '_PASS_RATE_1',    -- derived good/all, 0–100 %
      pfx || '_START_TIME_1',   -- ProcessTime START
      pfx || '_END_TIME_1',     -- ProcessTime COMPLETE
      pfx || '_ERROR_1'         -- Message ErrorText
    );
  ELSE
    RETURN;                     -- only CNC + CMM get native logging tables
  END IF;

  -- the real tables have no index, but the API pulls "latest N" constantly
  EXECUTE format(
    'CREATE INDEX IF NOT EXISTS %I ON public.%I ("TIME" DESC)',
    'idx_' || tbl || '_time', tbl
  );
END; $$ LANGUAGE plpgsql;

-- ---------- 2. auto-create on machine registration ----------
CREATE OR REPLACE FUNCTION efactory.ensure_logging_tables() RETURNS trigger AS $$
BEGIN
  PERFORM public.create_logging_tables(NEW.slug, NEW.kind);
  RETURN NEW;
END; $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_machine_logging ON efactory.machines;
CREATE TRIGGER trg_machine_logging AFTER INSERT ON efactory.machines
  FOR EACH ROW EXECUTE FUNCTION efactory.ensure_logging_tables();

-- ---------- 3. tables for the machines that already exist ----------
DO $$
DECLARE m RECORD;
BEGIN
  FOR m IN SELECT slug, kind FROM efactory.machines
           WHERE kind IN ('cnc','cmm') ORDER BY id LOOP
    PERFORM public.create_logging_tables(m.slug, m.kind);
  END LOOP;
END $$;

-- ---------- 4. retention ----------
-- Same cadence as db/schema.sql: raw samples kept 7 days. Only tables that
-- belong to machines registered in efactory.machines are trimmed — the real
-- logger's tables (loggingtable_vmc1160 / vmx1020) are left alone. The
-- per-minute oee_<slug> tables are small and kept, like efactory.oee_intervals.
CREATE OR REPLACE FUNCTION efactory.purge_old() RETURNS void AS $$
DECLARE m RECORD; tbl TEXT;
BEGIN
  DELETE FROM efactory.telemetry         WHERE ts < now() - INTERVAL '7 days';
  DELETE FROM efactory.machine_status    WHERE ts < now() - INTERVAL '30 days';
  DELETE FROM efactory.production_counts WHERE ts < now() - INTERVAL '90 days';
  -- oee_intervals & quality_measurements are kept (small, valuable history).
  FOR m IN SELECT slug FROM efactory.machines WHERE kind IN ('cnc','cmm') LOOP
    tbl := 'loggingtable_' || lower(regexp_replace(m.slug, '[^a-zA-Z0-9]+', '_', 'g'));
    IF to_regclass('public.' || tbl) IS NOT NULL THEN
      EXECUTE format('DELETE FROM public.%I WHERE "TIME" < now() - INTERVAL ''7 days''', tbl);
    END IF;
  END LOOP;
END; $$ LANGUAGE plpgsql;

COMMIT;
