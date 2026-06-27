"""
Real OEE for the VMX1020 CNC -> public.oee_vmx1020.

Implements the plant OEE formula on live logger data (1:1 with the reference
calc the plant supplied):

    elapsed_time = now - shift_start            (shift_start = 08:00 local today)
    Availability = run_time / elapsed_time      (clamped to <= 1.00)
    Performance  = (part_count * ideal_cycle) / run_time   (capped to <= 1.00)
    Quality      = ok_parts / (ok_parts + ng_parts)        (0 when ok = 0)
    OEE          = Availability * Performance * Quality

Availability is run time against WALL-CLOCK time since the shift started, NOT the
machine's POWER_ON counter -- per the reference, elapsed_time = "time right now"
minus 08:00 (override with KL_SHIFT_START="HH:MM"). Performance is capped at 100%
so a generous ideal cycle can't push OEE over 1.00.

Inputs (one read each tick):

  * public.loggingtable_vmx1020  -- latest row for the day; cumulative "H:MM:SS"
        run_time     = VMX1020_AUTO_OP_1      (time spent in automatic cycle)
        part_count   = VMX1020_PART_COUNT_1 (cumulative good+made part count;
                       now populated by the plant logger. If the column is ever
                       absent the job falls back to the CMM's inspected count --
                       see PART_COUNT_CANDIDATES.)

  * public.loggingtable_mitutoyo_cmm -- today's completed inspections; one part
        per distinct END_TIME, counted OK if its final CHAR_BAD = 0 else NG.

ideal_cycle is a fixed 50 minutes (override with KL_IDEAL_CYCLE_S, in seconds).

Run one shot (validate the numbers) or loop forever (~60s, like the OEE job):

    python -m collector.oee_vmx1020 --once
    python -m collector.oee_vmx1020 --once --date 2026-06-19
    python -m collector.oee_vmx1020                 # loop until Ctrl+C
"""
from __future__ import annotations

import argparse
import logging
import os
from datetime import date as date_cls
from datetime import datetime, time, timedelta

from collector.config import OEE_BRIDGE_SLUG
from collector.db import get_pool
from collector.runner import run, serve

log = logging.getLogger(__name__)

# Cache of the bridged slug's efactory.machines id (resolved once per process).
_bridge_mid: int | None = None
_bridge_lookup_done = False

# 50 minutes per part, per the reference calc. Override in seconds via env.
IDEAL_CYCLE_S = float(os.getenv("KL_IDEAL_CYCLE_S", str(50 * 60)))

# Availability window opens at this local time each day (elapsed = now - this).
SHIFT_START = os.getenv("KL_SHIFT_START", "08:00")

LOG_TABLE = "public.loggingtable_vmx1020"
CMM_TABLE = "public.loggingtable_mitutoyo_cmm"

# The plant logger now lands the part count in VMX1020_PART_COUNT_1. Keep the
# first name canonical (matches the VMX1020_*_1 convention); the rest are still
# accepted so the job keeps working whatever the plant team renames it to.
PART_COUNT_CANDIDATES = (
    "VMX1020_PART_COUNT_1",
    "VMX1020_PARTCOUNT_1",
    "VMX1020_PARTS_1",
    "VMX1020_PART_CNT_1",
)


# ── the formula (kept 1:1 with the reference calculation) ────────────────────
def hms_to_seconds(hms: str | None) -> float:
    """'H:MM:SS' cumulative counter -> seconds; 0.0 for blank/garbage input."""
    if not hms:
        return 0.0
    try:
        nums = [int(p) for p in hms.strip().split(":")]
    except ValueError:
        return 0.0
    while len(nums) < 3:
        nums.insert(0, 0)
    h, m, s = nums[-3], nums[-2], nums[-1]
    return h * 3600 + m * 60 + s


def _shift_start_seconds() -> float:
    """SHIFT_START ('HH:MM') as seconds past midnight; 08:00 -> 28800."""
    try:
        hh, mm = (int(x) for x in SHIFT_START.split(":")[:2])
        return hh * 3600 + mm * 60
    except (ValueError, TypeError):
        return 8 * 3600


def elapsed_seconds(now: datetime, day: date_cls) -> float:
    """Wall-clock seconds from ``day``'s shift start to ``now`` (>= 0).

    For today this is "time right now - 08:00"; for a past --date it spans the
    whole shift (start .. end of that day) so historical A stays meaningful."""
    start = datetime.combine(day, time()) + timedelta(seconds=_shift_start_seconds())
    end = now if day >= now.date() else datetime.combine(day, time(23, 59, 59))
    return max(0.0, (end - start).total_seconds())


def availability(run_s: float, elapsed_s: float) -> float:
    """run_time / elapsed_time, clamped to <= 1.00 (can't run more than the clock)."""
    if elapsed_s <= 0:
        return 0.0
    return min(1.0, run_s / elapsed_s)


def performance(run_s: float, ideal_s: float, part_count: int) -> float:
    """(part_count * ideal_cycle) / run_time, CAPPED at 1.00 (<= 100%)."""
    if part_count == 0 or run_s <= 0:
        return 0.0
    return min(1.0, (part_count * ideal_s) / run_s)


def quality(ok: int, ng: int) -> float:
    """OK / (OK+NG); 0 when no good parts (per the reference calc)."""
    if ok == 0:
        return 0.0
    return ok / (ok + ng)


# ── reads ────────────────────────────────────────────────────────────────────
def _to_int(v) -> int | None:
    if v is None:
        return None
    try:
        return int(str(v).strip())
    except (ValueError, TypeError):
        return None


async def _part_count_column(pool) -> str | None:
    rows = await pool.fetch(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = 'loggingtable_vmx1020'"
    )
    have = {r["column_name"] for r in rows}
    return next((c for c in PART_COUNT_CANDIDATES if c in have), None)


async def _read_cnc(pool, part_col: str | None, day: date_cls) -> dict | None:
    """Latest VMX1020 sample for ``day``: run seconds + part count (if present).

    Falls back to the latest row overall if the day has no rows yet (e.g. the
    plant logger is between writes)."""
    cols = '"VMX1020_AUTO_OP_1"'
    if part_col:
        cols += f', "{part_col}"'
    row = await pool.fetchrow(
        f'SELECT {cols} FROM {LOG_TABLE} WHERE "TIME"::date = $1 '
        f'ORDER BY "TIME" DESC LIMIT 1',
        day,
    )
    if row is None:
        row = await pool.fetchrow(
            f'SELECT {cols} FROM {LOG_TABLE} ORDER BY "TIME" DESC LIMIT 1'
        )
    if row is None:
        return None
    return {
        "run_s": hms_to_seconds(row["VMX1020_AUTO_OP_1"]),
        "part_count": _to_int(row[part_col]) if part_col else None,
    }


async def _read_quality(pool, day: date_cls) -> tuple[int, int]:
    """OK/NG part counts from CMM inspections completed on ``day``.

    Each distinct END_TIME is one finished inspection (one part); the part is OK
    when its final CHAR_BAD is 0, NG otherwise. Idle/empty rows (CHAR_ALL = 0)
    are ignored."""
    rows = await pool.fetch(
        f'''SELECT "MITUTOYOCMM_END_TIME_1" AS et,
                   max("MITUTOYOCMM_CHAR_BAD_1") AS bad
            FROM {CMM_TABLE}
            WHERE "TIME"::date = $1
              AND "MITUTOYOCMM_END_TIME_1" IS NOT NULL
              AND "MITUTOYOCMM_END_TIME_1" <> ''
              AND "MITUTOYOCMM_CHAR_ALL_1" > 0
            GROUP BY 1''',
        day,
    )
    ok = sum(1 for r in rows if (r["bad"] or 0) == 0)
    ng = sum(1 for r in rows if (r["bad"] or 0) > 0)
    return ok, ng


# ── write ──────────────────────────────────────────────────────────────────
def _r(v: float | None) -> float | None:
    return round(v, 4) if v is not None else None


async def _write(pool, a, p, q, o) -> None:
    """Upsert the current-minute row (same convention as write_oee_native)."""
    await pool.execute(
        "INSERT INTO public.oee_vmx1020 (time, availability, performance, quality, oee) "
        "VALUES (date_trunc('minute', now()), $1, $2, $3, $4) "
        "ON CONFLICT (time) DO UPDATE SET "
        "availability = EXCLUDED.availability, performance = EXCLUDED.performance, "
        "quality = EXCLUDED.quality, oee = EXCLUDED.oee",
        _r(a), _r(p), _r(q), _r(o),
    )


async def _bridge_to_dashboard(pool, a, p, q, o) -> None:
    """Mirror this compute into efactory.oee_intervals for OEE_BRIDGE_SLUG so the
    floor-map OEE panel (donut + trend + WS snapshot) shows the real VMX1020
    numbers instead of mock OEE. The mock skips OEE for that slug (see writers.py),
    so the latest row here is the one the dashboard reads. No-op if disabled or the
    slug isn't in efactory.machines (e.g. dashboard DB not seeded)."""
    global _bridge_mid, _bridge_lookup_done
    if not OEE_BRIDGE_SLUG:
        return
    if not _bridge_lookup_done:
        _bridge_mid = await pool.fetchval(
            "SELECT id FROM efactory.machines WHERE slug = $1", OEE_BRIDGE_SLUG
        )
        _bridge_lookup_done = True
        if _bridge_mid is None:
            log.warning(
                "oee_vmx1020: bridge slug %r not in efactory.machines -- "
                "dashboard OEE panel won't update", OEE_BRIDGE_SLUG
            )
    if _bridge_mid is None:
        return
    # kind is auto-stamped by trg_oee_kind; same upsert shape as db.write_oee.
    await pool.execute(
        "INSERT INTO efactory.oee_intervals "
        "(machine_id, interval_start, interval_end, availability, performance, quality, oee) "
        "VALUES ($1, date_trunc('minute', now()), date_trunc('minute', now()) + interval '1 minute', "
        "$2, $3, $4, $5) "
        "ON CONFLICT (machine_id, interval_start) DO UPDATE SET "
        "availability = EXCLUDED.availability, performance = EXCLUDED.performance, "
        "quality = EXCLUDED.quality, oee = EXCLUDED.oee, interval_end = EXCLUDED.interval_end",
        _bridge_mid, _r(a), _r(p), _r(q), _r(o),
    )


# ── one compute + write cycle ────────────────────────────────────────────────
async def compute_once(day: date_cls | None = None) -> dict | None:
    pool = await get_pool()
    now = datetime.now()
    day = day or now.date()

    part_col = await _part_count_column(pool)
    cnc = await _read_cnc(pool, part_col, day)
    if cnc is None:
        log.warning("oee_vmx1020: no rows in %s yet -- nothing to compute", LOG_TABLE)
        return None

    ok, ng = await _read_quality(pool, day)

    part_count = cnc["part_count"]
    part_src = part_col or "(none)"
    if part_count is None:
        part_count = ok + ng  # fallback until the VMX1020 part-count column lands
        part_src = "CMM inspected count (fallback)"

    elapsed_s = elapsed_seconds(now, day)
    a = availability(cnc["run_s"], elapsed_s)
    p = performance(cnc["run_s"], IDEAL_CYCLE_S, part_count)
    q = quality(ok, ng)
    o = a * p * q

    await _write(pool, a, p, q, o)
    await _bridge_to_dashboard(pool, a, p, q, o)
    log.info(
        "oee_vmx1020: A=%.4f P=%.4f Q=%.4f OEE=%.4f (%.1f%%) | run=%.0fs "
        "elapsed=%.0fs ideal=%.0fs parts=%d [%s] ok=%d ng=%d",
        a, p, q, o, o * 100,
        cnc["run_s"], elapsed_s, IDEAL_CYCLE_S, part_count, part_src, ok, ng,
    )
    return {"availability": a, "performance": p, "quality": q, "oee": o}


async def _amain(once: bool, day: date_cls | None) -> None:
    pool = await get_pool()
    # Self-bootstrap so a fresh checkout works without running the migration.
    await pool.execute(
        "CREATE TABLE IF NOT EXISTS public.oee_vmx1020 ("
        "time timestamp without time zone PRIMARY KEY, "
        "availability numeric(10,4), performance numeric(10,4), "
        "quality numeric(10,4), oee numeric(10,4))"
    )
    try:
        if once:
            await compute_once(day)
        else:
            await serve("oee-vmx1020", compute_once, interval_s=60.0)
    finally:
        await pool.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Compute OEE for the VMX1020 CNC.")
    ap.add_argument("--once", action="store_true", help="compute one row and exit")
    ap.add_argument(
        "--date", default="",
        help="quality day as YYYY-MM-DD (default: today); use to validate against historical CMM data",
    )
    args = ap.parse_args()
    day = datetime.strptime(args.date, "%Y-%m-%d").date() if args.date else None
    run(_amain(args.once, day))
