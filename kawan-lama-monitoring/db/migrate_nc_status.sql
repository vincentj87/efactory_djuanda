-- ============================================================
-- Migration: live NC operation-status for the real Mitsubishi CNCs.
--
-- The plant logger writes an operation-status code 0-7 into each machine's
-- native table (public.loggingtable_vmx1020 / _vmc1160), column
-- "<PREFIX>_NC_RUN_STATUS_1":
--   0 RST (Resetting NC)            4 SYN (Synchronizing)
--   1 EMG (In emergency stop)       5 CRS (Cross conversion waiting)
--   2 RDY (Operation completed)     6 BST (In block stop)
--   3 AUT (In automatic operation)  7 HLD (Operation halted)
--
-- collector/status_nc.py maps that code to the dashboard's run/sb/off status
-- (drives the floor-plan colour via efactory.machine_status) AND records the
-- exact NC state here so the machine detail page can show the text
-- ("AUT - In automatic operation"). One row per bridged machine, upserted.
--
-- Idempotent. The job also self-bootstraps this table, so running the
-- migration is optional; kept here so the schema is documented + explicit:
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/migrate_nc_status.sql
-- ============================================================

BEGIN;

CREATE TABLE IF NOT EXISTS efactory.machine_nc_status (
  machine_id INT PRIMARY KEY REFERENCES efactory.machines(id),
  nc_code    INT,                       -- raw 0-7 from the logger ("" / NULL until seen)
  code       TEXT,                       -- RST / EMG / RDY / AUT / SYN / CRS / BST / HLD
  label      TEXT,                       -- human meaning, e.g. "In automatic operation"
  status     TEXT,                       -- mapped dashboard status: run / sb / off
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMIT;
