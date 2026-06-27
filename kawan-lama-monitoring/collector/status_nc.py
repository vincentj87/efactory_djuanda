"""
Real NC operation-status bridge for the Mitsubishi-logger CNCs.

The plant logger writes an operation-status code 0-7 into each machine's native
table (``public.loggingtable_vmx1020`` / ``_vmc1160``), column
``<PREFIX>_NC_RUN_STATUS_1``. This job reads the latest value and bridges it onto
a dashboard node:

  * the run/sb/off colour  -> efactory.machine_status (floor plan + timeline)
  * the exact NC state     -> efactory.machine_nc_status (detail-page text)

It is the status twin of ``collector/oee_vmx1020.py`` (which bridges the real
VMX1020 OEE onto the same ``gut-feeler`` node). The mock is told to skip writing
``machine_status`` for the bridged slugs (config.STATUS_BRIDGE_SLUGS, honoured in
writers.persist), so this job owns their live status and the two don't fight.

NC run-status -> dashboard mapping (operation status, code: abbr / meaning):
  0 RST  Resetting NC              -> sb
  1 EMG  In emergency stop         -> off
  2 RDY  Operation completed state -> sb
  3 AUT  In automatic operation    -> run
  4 SYN  Synchronizing             -> run
  5 CRS  Cross conversion waiting  -> run
  6 BST  In block stop             -> sb
  7 HLD  Operation halted          -> sb

Run one shot (validate) or loop forever (~5s):

    python -m collector.status_nc --once
    python -m collector.status_nc                 # loop until Ctrl+C
"""
from __future__ import annotations

import argparse
import logging

from collector.db import get_machine_id, get_pool, write_machine_status, write_nc_status
from collector.runner import run, serve

log = logging.getLogger(__name__)

# code -> (abbr, human meaning, dashboard status). The one source of truth for
# the mapping; mirrored in db/migrate_nc_status.sql and the frontend has no copy
# (it just renders the text the API serves).
NC_MAP: dict[int, tuple[str, str, str]] = {
    0: ("RST", "Resetting NC", "sb"),
    1: ("EMG", "In emergency stop", "off"),
    2: ("RDY", "Operation completed state", "sb"),
    3: ("AUT", "In automatic operation", "run"),
    4: ("SYN", "Synchronizing", "run"),
    5: ("CRS", "Cross conversion waiting", "run"),
    6: ("BST", "In block stop", "sb"),
    7: ("HLD", "Operation halted", "sb"),
}

# dashboard slug -> (real logger table, preferred NC-status column names). The
# real VMX1020 table actually names it "VMC1020_NC_RUN_STATUS" (sic — VMC prefix,
# no _1 suffix), so naming is inconsistent: we try these names first, then fall
# back to ANY column matching '%RUN_STATUS%' (see _status_column). Resolved
# against information_schema each tick (cheap, and survives the column landing
# later for vmc1160).
# NOTE: gut-feeler (Feeler VMX-1020) is intentionally NOT here — it's a full real
# collector source (collector/real.RealVmx1020) that writes its own status + NC
# text from loggingtable_vmx1020. Only machines without a real source are bridged.
BRIDGES: dict[str, tuple[str, tuple[str, ...]]] = {
    "gut-vmc1160": (
        "loggingtable_vmc1160",
        ("VMC1160_NC_RUN_STATUS", "VMC1160_NC_RUN_STATUS_1"),
    ),
}


def _to_int(v) -> int | None:
    """'3' / 3 / ' 3 ' -> 3; blank / garbage -> None."""
    if v is None:
        return None
    try:
        return int(str(v).strip())
    except (ValueError, TypeError):
        return None


async def _status_column(pool, table: str, candidates: tuple[str, ...]) -> str | None:
    """Resolve the NC-status column in ``table``: a preferred candidate if present,
    else any column whose name contains 'RUN_STATUS' (case-insensitive). Returns
    None when the table has no such column (job then skips that machine)."""
    rows = await pool.fetch(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = $1",
        table,
    )
    have = [r["column_name"] for r in rows]
    have_set = set(have)
    hit = next((c for c in candidates if c in have_set), None)
    if hit:
        return hit
    return next((c for c in have if "run_status" in c.lower()), None)


async def _read_nc_code(pool, table: str, col: str) -> int | None:
    """Latest (most recent "TIME") NC run-status code in ``table``."""
    row = await pool.fetchrow(
        f'SELECT "{col}" AS v FROM public.{table} ORDER BY "TIME" DESC LIMIT 1'
    )
    return _to_int(row["v"]) if row else None


async def _current_status(pool, machine_id: int) -> str | None:
    """The status the UI currently shows, so we only append a machine_status
    history row when it actually changes."""
    return await pool.fetchval(
        "SELECT status FROM efactory.machine_status_current WHERE machine_id = $1",
        machine_id,
    )


async def _bridge_one(pool, slug: str, table: str, candidates: tuple[str, ...]) -> bool:
    mid = await get_machine_id(slug)
    if mid is None:
        log.warning("status_nc: slug %r not in efactory.machines -- skipping", slug)
        return False
    if await pool.fetchval("SELECT to_regclass($1)", f"public.{table}") is None:
        log.warning("status_nc: %s missing for %s -- skipping", table, slug)
        return False
    col = await _status_column(pool, table, candidates)
    if col is None:
        log.warning(
            "status_nc: no NC-status column %s in public.%s -- skipping %s",
            candidates, table, slug,
        )
        return False

    code = await _read_nc_code(pool, table, col)
    if code is None or code not in NC_MAP:
        log.info("status_nc: %s -> no/unknown NC code (%r) yet -- leaving as-is", slug, code)
        return False

    abbr, label, status = NC_MAP[code]
    await write_nc_status(mid, code, abbr, label, status)
    prev = await _current_status(pool, mid)
    changed = prev != status
    if changed:
        await write_machine_status(mid, status)
    log.info(
        "status_nc: %s NC=%d %s (%s) -> %s%s",
        slug, code, abbr, label, status, "" if changed else " [unchanged]",
    )
    return changed


async def bridge_once() -> None:
    pool = await get_pool()
    for slug, (table, candidates) in BRIDGES.items():
        await _bridge_one(pool, slug, table, candidates)


async def _amain(once: bool) -> None:
    pool = await get_pool()
    # Self-bootstrap so a fresh checkout works without running the migration.
    await pool.execute(
        "CREATE TABLE IF NOT EXISTS efactory.machine_nc_status ("
        "machine_id INT PRIMARY KEY REFERENCES efactory.machines(id), "
        "nc_code INT, code TEXT, label TEXT, status TEXT, "
        "updated_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )
    try:
        if once:
            await bridge_once()
        else:
            await serve("status-nc", bridge_once, interval_s=5.0)
    finally:
        await pool.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Bridge real NC run-status onto the dashboard.")
    ap.add_argument("--once", action="store_true", help="bridge one cycle and exit")
    args = ap.parse_args()
    run(_amain(args.once))
