-- ============================================================
-- Reset (2026-06-12): rebuild the Mitutoyo CMM footprint around the
-- real MTConnect /current stream (collector/adapters/sample_mtconnect.xml).
--
-- The old loggingtable_mitutoyo_cmm carried per-feature nominal/actual
-- columns the agent never publishes; the new shape mirrors the data items
-- it does (execution, mode, program, part, serial, temperature,
-- characteristic counts, process times, error text).
--
-- Run AFTER db/migrate_logging_tables.sql (which installs the updated
-- create_logging_tables function):
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/migrate_logging_tables.sql
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/reset_cmm.sql
--
-- Destructive for mitutoyo-cmm history only; all other machines untouched.
-- ============================================================

BEGIN;

-- 1. native logging table: drop the old shape, recreate the new one
DROP TABLE IF EXISTS public.loggingtable_mitutoyo_cmm;
SELECT public.create_logging_tables('mitutoyo-cmm', 'cmm');

-- 2. purge stale CMM rows (old mock + old metrics shape) from the serving layer
DELETE FROM efactory.telemetry            WHERE machine_id = (SELECT id FROM efactory.machines WHERE slug = 'mitutoyo-cmm');
DELETE FROM efactory.machine_status       WHERE machine_id = (SELECT id FROM efactory.machines WHERE slug = 'mitutoyo-cmm');
DELETE FROM efactory.machine_status_current WHERE machine_id = (SELECT id FROM efactory.machines WHERE slug = 'mitutoyo-cmm');
DELETE FROM efactory.production_counts    WHERE machine_id = (SELECT id FROM efactory.machines WHERE slug = 'mitutoyo-cmm');
DELETE FROM efactory.quality_measurements WHERE machine_id = (SELECT id FROM efactory.machines WHERE slug = 'mitutoyo-cmm');

COMMIT;
