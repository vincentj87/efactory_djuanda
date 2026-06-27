-- ============================================================
-- One-off: remove the PUDU AMR (dropped from the floor roster).
--
-- The machine was deleted from machines.seed.json, so once the collector is
-- RESTARTED it no longer writes data for it. Run this AFTER restarting the
-- collector (otherwise live telemetry inserts hit the FK and block the delete):
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/drop_pudu_amr.sql
-- Idempotent: does nothing if pudu-amr is already gone.
-- ============================================================

BEGIN;

DO $$
DECLARE mid INT;
BEGIN
  SELECT id INTO mid FROM efactory.machines WHERE slug = 'pudu-amr';
  IF mid IS NULL THEN
    RAISE NOTICE 'pudu-amr already removed';
    RETURN;
  END IF;
  DELETE FROM efactory.machine_nc_status       WHERE machine_id = mid;
  DELETE FROM efactory.oee_intervals           WHERE machine_id = mid;
  DELETE FROM efactory.production_counts       WHERE machine_id = mid;
  DELETE FROM efactory.quality_measurements    WHERE machine_id = mid;
  DELETE FROM efactory.telemetry               WHERE machine_id = mid;
  DELETE FROM efactory.machine_status          WHERE machine_id = mid;
  DELETE FROM efactory.machine_status_current  WHERE machine_id = mid;
  DELETE FROM efactory.energy_readings         WHERE ref = 'pudu-amr';
  DELETE FROM efactory.machines                WHERE id = mid;
  RAISE NOTICE 'removed pudu-amr (id=%) and its dependent rows', mid;
END $$;

COMMIT;
