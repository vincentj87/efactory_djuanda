import json
import os
import re

import asyncpg

_pool: asyncpg.Pool | None = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        # The collectors run as ONE process (python -m collector) sharing this
        # single pool — the one gate to the DB. ~11 machine tasks tick every few
        # seconds with short writes, so a small pool is plenty. The cap matters:
        # asyncpg defaults to 10 connections, and the old one-process-per-machine
        # layout opened 10×N and exhausted Postgres' max_connections (default
        # 100): "FATAL: sorry, too many clients already".
        _pool = await asyncpg.create_pool(
            os.environ["DATABASE_URL"],
            server_settings={"search_path": "efactory,public"},
            min_size=2,
            max_size=8,
        )
    return _pool


async def get_machine_id(slug: str) -> int | None:
    pool = await get_pool()
    row = await pool.fetchrow(
        "SELECT id FROM efactory.machines WHERE slug = $1", slug
    )
    return row["id"] if row else None


async def write_machine_status(machine_id: int, status: str) -> None:
    pool = await get_pool()
    await pool.execute(
        "INSERT INTO efactory.machine_status (machine_id, status) VALUES ($1, $2)",
        machine_id, status,
    )


async def write_nc_status(
    machine_id: int, nc_code: int | None, code: str, label: str, status: str,
) -> None:
    """Upsert the latest real NC operation-status for a machine (one row each).

    Drives the detail page's NC-state text; the run/sb/off colour is written
    separately to machine_status. See collector/status_nc.py and
    db/migrate_nc_status.sql."""
    pool = await get_pool()
    await pool.execute(
        "INSERT INTO efactory.machine_nc_status "
        "(machine_id, nc_code, code, label, status, updated_at) "
        "VALUES ($1, $2, $3, $4, $5, now()) "
        "ON CONFLICT (machine_id) DO UPDATE SET "
        "nc_code = EXCLUDED.nc_code, code = EXCLUDED.code, label = EXCLUDED.label, "
        "status = EXCLUDED.status, updated_at = EXCLUDED.updated_at",
        machine_id, nc_code, code, label, status,
    )


async def write_telemetry(machine_id: int, payload: dict) -> None:
    pool = await get_pool()
    await pool.execute(
        "INSERT INTO efactory.telemetry (machine_id, payload) VALUES ($1, $2::jsonb)",
        machine_id, json.dumps(payload),
    )


async def write_counts(
    machine_id: int, ok: int, ng: int, part_no: str = "", program: str = "",
) -> None:
    """Record cumulative "today so far" OK/NG counts for ANY machine kind.

    One row per change (latest row = current totals), into the normalized
    `production_counts` table. `kind` and `total_count` are filled by the DB
    (trg_counts_kind trigger / generated column), so every kind shares one
    consistent shape. Kept 90 days (see db/schema.sql purge_old)."""
    pool = await get_pool()
    await pool.execute(
        """INSERT INTO efactory.production_counts (machine_id, ok_count, ng_count, part_no, program)
           VALUES ($1, $2, $3, $4, $5)""",
        machine_id, max(0, ok), max(0, ng), part_no, program,
    )


async def write_quality(
    machine_id: int, feat: str, nom: float, act: float,
    tol_hi: float, tol_lo: float, part_no: str,
) -> None:
    result = "OK" if tol_lo <= act <= tol_hi else "NG"
    pool = await get_pool()
    await pool.execute(
        """INSERT INTO efactory.quality_measurements
           (machine_id, feature, nominal, actual, tol_hi, tol_lo, result, part_no)
           VALUES ($1, $2, $3, $4, $5, $6, $7, $8)""",
        machine_id, feat, nom, act, tol_hi, tol_lo, result, part_no,
    )


async def write_oee(
    machine_id: int, availability: float, performance: float, quality: float,
) -> None:
    """Upsert the current-minute OEE interval for a machine.

    One row per machine per minute (keyed on date_trunc('minute', now())); ticks
    within the same minute overwrite it in place so the latest values stay live.
    """
    oee = availability * performance * quality
    pool = await get_pool()
    await pool.execute(
        """INSERT INTO efactory.oee_intervals
               (machine_id, interval_start, interval_end,
                availability, performance, quality, oee)
           VALUES ($1,
                   date_trunc('minute', now()),
                   date_trunc('minute', now()) + interval '1 minute',
                   $2, $3, $4, $5)
           ON CONFLICT (machine_id, interval_start) DO UPDATE SET
               availability = EXCLUDED.availability,
               performance  = EXCLUDED.performance,
               quality      = EXCLUDED.quality,
               oee          = EXCLUDED.oee,
               interval_end = EXCLUDED.interval_end""",
        machine_id,
        round(availability, 4), round(performance, 4),
        round(quality, 4), round(oee, 4),
    )


# ── native Mitsubishi-logger tables (public.loggingtable_* / public.oee_*) ──
# Same naming as db/migrate_logging_tables.sql: table suffix from the slug
# with non-alnum runs collapsed to '_', column prefix from the slug uppercased
# with non-alnum dropped (mirrors loggingtable_vmc1160 / VMC1160_CYCLE_1).

def _native_names(slug: str) -> tuple[str, str]:
    suffix = re.sub(r"[^a-z0-9]+", "_", slug.lower()).strip("_")
    prefix = re.sub(r"[^A-Z0-9]", "", slug.upper())
    return suffix, prefix


async def write_cnc_logging(
    slug: str, *, prg_main: str, clock: str, date: str, spindle_speed: int,
    cycle: str, auto_op: str, cutting: str, power_on: str,
) -> None:
    """One raw sample row in the native CNC logger format.

    Counters (cycle/auto_op/cutting/power_on) are cumulative "H:MM:SS" strings,
    exactly as the real logger writes them into loggingtable_vmc1160."""
    suffix, p = _native_names(slug)
    pool = await get_pool()
    await pool.execute(
        f'INSERT INTO public.loggingtable_{suffix} '
        f'("TIME", "{p}_PrgMain_1", "{p}_TIME_1", "{p}_DATE_1", "{p}_SpindelSpeed_1", '
        f'"{p}_CYCLE_1", "{p}_AUTO_OP_1", "{p}_CUTTING_1", "{p}_POWER_ON_1") '
        "VALUES (now(), $1, $2, $3, $4, $5, $6, $7, $8)",
        prg_main, clock, date, spindle_speed, cycle, auto_op, cutting, power_on,
    )


async def write_cmm_logging(
    slug: str, *, execution: str, mode: str, func_mode: str, program: str,
    part: str, serial: str, temperature: float, char_all: int, char_good: int,
    char_bad: int, pass_rate: float, start_time: str, end_time: str, error: str,
) -> None:
    """One raw sample row in the native logger format for the MTConnect CMM —
    one column per data item the Mitutoyo agent's /current stream publishes."""
    suffix, p = _native_names(slug)
    pool = await get_pool()
    await pool.execute(
        f'INSERT INTO public.loggingtable_{suffix} '
        f'("TIME", "{p}_EXECUTION_1", "{p}_MODE_1", "{p}_FUNCMODE_1", "{p}_PROGRAM_1", '
        f'"{p}_PART_1", "{p}_SERIAL_1", "{p}_TEMPERATURE_1", "{p}_CHAR_ALL_1", '
        f'"{p}_CHAR_GOOD_1", "{p}_CHAR_BAD_1", "{p}_PASS_RATE_1", "{p}_START_TIME_1", '
        f'"{p}_END_TIME_1", "{p}_ERROR_1") '
        "VALUES (now(), $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)",
        execution, mode, func_mode, program, part, serial, temperature,
        char_all, char_good, char_bad, pass_rate, start_time, end_time, error,
    )


async def write_edm_logging(
    *,
    available: bool, job: str, material: str, taper: str, machining_time: str,
    plate_thk: float, wire_dia: float, wire_offset: float, roughness: float,
    wire_mode: str, spark_mode: str, work_coord: str,
    pos_x: float, pos_y: float, pos_z: float, pos_u: float, pos_v: float,
    prog_header: str, mcodes: str,
) -> None:
    """One raw sample row in public.loggingtable_mv1200s — all fields decoded from
    the MTConnect agent's /current response by mtconnect_edm.parse_mv1200()."""
    pool = await get_pool()
    await pool.execute(
        "INSERT INTO public.loggingtable_mv1200s ("
        "time, mv1200s_available, mv1200s_job, mv1200s_material, "
        "mv1200s_taper, mv1200s_machining_time, mv1200s_plate_thk, "
        "mv1200s_wire_dia, mv1200s_wire_offset, mv1200s_roughness, "
        "mv1200s_wire_mode, mv1200s_spark_mode, mv1200s_work_coord, "
        "mv1200s_posx, mv1200s_posy, mv1200s_posz, "
        "mv1200s_posu, mv1200s_posv, "
        "mv1200s_prog_header, mv1200s_mcodes"
        ") VALUES (now(), $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, "
        "$13, $14, $15, $16, $17, $18, $19)",
        available, job, material, taper, machining_time,
        plate_thk, wire_dia, wire_offset, roughness,
        wire_mode, spark_mode, work_coord,
        pos_x, pos_y, pos_z, pos_u, pos_v,
        prog_header, mcodes,
    )


async def write_oee_native(
    slug: str, availability: float, performance: float, quality: float,
) -> None:
    """Upsert the current-minute row of public.oee_<slug> (oee_vmc1160 shape)."""
    suffix, _ = _native_names(slug)
    pool = await get_pool()
    await pool.execute(
        f"INSERT INTO public.oee_{suffix} (time, availability, performance, quality, oee) "
        "VALUES (date_trunc('minute', now()), $1, $2, $3, $4) "
        "ON CONFLICT (time) DO UPDATE SET "
        "availability = EXCLUDED.availability, performance = EXCLUDED.performance, "
        "quality = EXCLUDED.quality, oee = EXCLUDED.oee",
        round(availability, 4), round(performance, 4), round(quality, 4),
        round(availability * performance * quality, 4),
    )


async def write_energy(scope: str, ref: str, kwh: float, kw: float) -> None:
    pool = await get_pool()
    await pool.execute(
        "INSERT INTO efactory.energy_readings (scope, ref, kwh, kw) VALUES ($1, $2, $3, $4)",
        scope, ref, kwh, kw,
    )
