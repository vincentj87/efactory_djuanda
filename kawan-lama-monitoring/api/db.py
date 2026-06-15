import json
import os
import re
from datetime import datetime
from decimal import Decimal
from typing import Any

import asyncpg

_pool: asyncpg.Pool | None = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            os.environ["DATABASE_URL"],
            server_settings={"search_path": "efactory,public"},
        )
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


def _parse_jsonb(raw: Any) -> dict:
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return raw
    return json.loads(raw)


def _parse_ts(s: str) -> datetime:
    """ISO-8601 string -> datetime ('Z' suffix included; asyncpg needs datetime)."""
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _row_to_snapshot(
    row: asyncpg.Record,
    oee_row: asyncpg.Record | None = None,
    counts_row: asyncpg.Record | None = None,
) -> dict:
    payload = _parse_jsonb(row["payload"])
    updated_at = row["updated_at"]
    snap: dict = {
        "slug": row["slug"],
        "name": row["name"],
        "type": row["type"],
        "kind": row["kind"],
        "zone": row["zone"] or "",
        "status": row["status"] or "off",
        "updatedAt": updated_at.isoformat() if updated_at else None,
        "rh": payload.get("rh", 0),
        "ut": payload.get("ut", 0),
        "kw": payload.get("kw", 0),
        "metrics": payload.get("metrics", {}),
    }
    if oee_row:
        snap["oee"] = {
            "A": float(oee_row["availability"] or 0),
            "P": float(oee_row["performance"] or 0),
            "Q": float(oee_row["quality"] or 0),
        }
    if counts_row:
        snap["counts"] = {
            "ok": counts_row["ok_count"],
            "ng": counts_row["ng_count"],
            "total": counts_row["total_count"],
            "ts": counts_row["ts"].isoformat() if counts_row["ts"] else None,
        }
    return snap


async def fetch_snapshot(slug: str) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM efactory.v_machine_latest WHERE slug = $1", slug
        )
        if row is None:
            return None
        oee_row = await conn.fetchrow(
            """SELECT availability, performance, quality
               FROM efactory.v_oee_latest WHERE machine_id = $1""",
            row["id"],
        )
        counts_row = await conn.fetchrow(
            """SELECT ok_count, ng_count, total_count, ts
               FROM efactory.v_okng_latest WHERE machine_id = $1""",
            row["id"],
        )
        return _row_to_snapshot(row, oee_row, counts_row)


async def fetch_all_snapshots() -> list[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT * FROM efactory.v_machine_latest ORDER BY id"
        )
        oee_rows = await conn.fetch(
            """SELECT machine_id, availability, performance, quality
               FROM efactory.v_oee_latest"""
        )
        counts_rows = await conn.fetch(
            """SELECT machine_id, ok_count, ng_count, total_count, ts
               FROM efactory.v_okng_latest"""
        )
        oee_map = {r["machine_id"]: r for r in oee_rows}
        counts_map = {r["machine_id"]: r for r in counts_rows}
        return [
            _row_to_snapshot(r, oee_map.get(r["id"]), counts_map.get(r["id"]))
            for r in rows
        ]


async def fetch_okng_series(slug: str, date: str = "") -> dict:
    """OK/NG counts for a machine on `date` (default today): latest cumulative
    totals + hourly trend, read from efactory.production_counts."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        m = await conn.fetchrow("SELECT id FROM efactory.machines WHERE slug = $1", slug)
        if m is None:
            return {"latest": None, "trend": []}
        mid = m["id"]
        if date:
            day_cond, params = "DATE(ts) = $2::date", [mid, date]
        else:
            day_cond, params = "DATE(ts) = CURRENT_DATE", [mid]
        rows = await conn.fetch(
            f"""SELECT DISTINCT ON (date_trunc('hour', ts))
                       date_trunc('hour', ts) AS hour, ok_count, ng_count, total_count
                FROM efactory.production_counts
                WHERE machine_id = $1 AND {day_cond}
                ORDER BY date_trunc('hour', ts), ts DESC""",
            *params,
        )
        latest = await conn.fetchrow(
            """SELECT kind, ts, ok_count, ng_count, total_count, yield, part_no, program
               FROM efactory.v_okng_latest WHERE machine_id = $1""",
            mid,
        )
    trend = [
        {
            "ts": r["hour"].strftime("%H:00"),
            "ok": r["ok_count"], "ng": r["ng_count"], "total": r["total_count"],
        }
        for r in rows
    ]
    latest_d = (
        {
            "kind": latest["kind"],
            "ts": latest["ts"].isoformat() if latest["ts"] else None,
            "ok": latest["ok_count"], "ng": latest["ng_count"],
            "total": latest["total_count"],
            "yield": float(latest["yield"]) if latest["yield"] is not None else None,
            "partNo": latest["part_no"], "program": latest["program"],
        }
        if latest else None
    )
    return {"latest": latest_d, "trend": trend}


async def fetch_okng_by_kind() -> list[dict]:
    """Latest OK/NG totals rolled up per machine TYPE (one row per kind)."""
    pool = await get_pool()
    rows = await pool.fetch(
        "SELECT * FROM efactory.v_okng_by_kind ORDER BY kind"
    )
    return [
        {
            "kind": r["kind"],
            "machines": r["machines"],
            "ok": int(r["ok_count"] or 0),
            "ng": int(r["ng_count"] or 0),
            "total": int(r["total_count"] or 0),
            "yield": float(r["yield"]) if r["yield"] is not None else None,
            "updatedAt": r["updated_at"].isoformat() if r["updated_at"] else None,
        }
        for r in rows
    ]


async def fetch_oee_by_kind() -> list[dict]:
    """Latest OEE rolled up per machine TYPE (one row per kind)."""
    pool = await get_pool()
    rows = await pool.fetch(
        "SELECT * FROM efactory.v_oee_by_kind ORDER BY kind"
    )
    return [
        {
            "kind": r["kind"],
            "machines": r["machines"],
            "A": float(r["availability"] or 0),
            "P": float(r["performance"] or 0),
            "Q": float(r["quality"] or 0),
            "oee": float(r["oee"] or 0),
            "updatedAt": r["updated_at"].isoformat() if r["updated_at"] else None,
        }
        for r in rows
    ]


async def fetch_status_current() -> list[dict]:
    """Current status of every machine — one row each, straight from
    efactory.machine_status_current (the table the floor plan mirrors)."""
    pool = await get_pool()
    rows = await pool.fetch(
        "SELECT * FROM efactory.machine_status_current ORDER BY machine_id"
    )
    return [
        {
            "slug": r["slug"],
            "kind": r["kind"],
            "status": r["status"],
            "updatedAt": r["updated_at"].isoformat() if r["updated_at"] else None,
        }
        for r in rows
    ]


async def fetch_status_by_kind() -> list[dict]:
    """Status rolled up per machine TYPE (one row per kind: run/sb/off counts)."""
    pool = await get_pool()
    rows = await pool.fetch(
        "SELECT * FROM efactory.v_status_by_kind ORDER BY kind"
    )
    return [
        {
            "kind": r["kind"],
            "machines": r["machines"],
            "run": r["run"], "sb": r["sb"], "off": r["off"],
            "updatedAt": r["updated_at"].isoformat() if r["updated_at"] else None,
        }
        for r in rows
    ]


async def fetch_oee_series(slug: str, date: str = "") -> dict:
    """OEE for a machine on `date` (default today): hourly-averaged trend + latest
    A/P/Q. Reads efactory.oee_intervals (written ~1/min by the OEE job / mock)."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        m = await conn.fetchrow("SELECT id FROM efactory.machines WHERE slug = $1", slug)
        if m is None:
            return {"latest": None, "trend": []}
        mid = m["id"]
        if date:
            day_cond, params = "DATE(interval_start) = $2::date", [mid, date]
        else:
            day_cond, params = "DATE(interval_start) = CURRENT_DATE", [mid]
        rows = await conn.fetch(
            f"""SELECT date_trunc('hour', interval_start) AS hour,
                       AVG(oee) AS oee, AVG(availability) AS a,
                       AVG(performance) AS p, AVG(quality) AS q
                FROM efactory.oee_intervals
                WHERE machine_id = $1 AND {day_cond}
                GROUP BY hour ORDER BY hour""",
            *params,
        )
        latest = await conn.fetchrow(
            """SELECT availability, performance, quality, oee
               FROM efactory.oee_intervals
               WHERE machine_id = $1
               ORDER BY interval_start DESC LIMIT 1""",
            mid,
        )
    trend = [
        {
            "ts": r["hour"].strftime("%H:00"),
            "value": round(float(r["oee"] or 0) * 100, 1),
            "A": round(float(r["a"] or 0) * 100, 1),
            "P": round(float(r["p"] or 0) * 100, 1),
            "Q": round(float(r["q"] or 0) * 100, 1),
        }
        for r in rows
    ]
    latest_d = (
        {
            "A": float(latest["availability"] or 0),
            "P": float(latest["performance"] or 0),
            "Q": float(latest["quality"] or 0),
            "oee": round(float(latest["oee"] or 0) * 100, 1),
        }
        if latest else None
    )
    return {"latest": latest_d, "trend": trend}


async def fetch_availability(slug: str, date: str = "") -> dict:
    """Run/standby/off split for a machine over `date` (default today), derived
    from efactory.machine_status event rows. Each row marks a status change; a
    status holds until the next row (the last extends to 'now' on the current
    day). Includes the carry-in status active at the start of the day so the
    timeline covers the full window. Returns ordered segments + runtime hours."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        m = await conn.fetchrow("SELECT id FROM efactory.machines WHERE slug = $1", slug)
        if m is None:
            return {"segments": [], "runHours": 0.0}
        mid = m["id"]
        anchor = "$2::timestamptz" if date else "now()"
        params = [mid, date] if date else [mid]
        # Status active just before the day started (carry-in), defaulting to off.
        carry = await conn.fetchval(
            f"""SELECT status FROM efactory.machine_status
                WHERE machine_id = $1 AND ts < date_trunc('day', {anchor})
                ORDER BY ts DESC LIMIT 1""",
            *params,
        )
        rows = await conn.fetch(
            f"""SELECT ts, status FROM efactory.machine_status
                WHERE machine_id = $1
                  AND ts >= date_trunc('day', {anchor})
                  AND ts <  date_trunc('day', {anchor}) + interval '1 day'
                ORDER BY ts ASC""",
            *params,
        )
        # Window: [day_start, min(now, day_end)]; on past dates the whole day.
        bounds = await conn.fetchrow(
            f"""SELECT date_trunc('day', {anchor}) AS day_start,
                       LEAST(now(), date_trunc('day', {anchor}) + interval '1 day') AS day_end""",
            *params,
        )

    day_start, day_end = bounds["day_start"], bounds["day_end"]
    secs = {"run": 0.0, "sb": 0.0, "off": 0.0}
    cursor = day_start
    cur_status = carry or "off"
    for r in rows:
        ts = r["ts"] if r["ts"] > cursor else cursor
        if ts > day_end:
            break
        secs[cur_status] = secs.get(cur_status, 0.0) + (ts - cursor).total_seconds()
        cursor, cur_status = ts, r["status"]
    if cursor < day_end:
        secs[cur_status] = secs.get(cur_status, 0.0) + (day_end - cursor).total_seconds()

    total = sum(secs.values()) or 1.0
    segments = [{"status": k, "pct": round(secs[k] / total, 4)} for k in ("run", "sb", "off")]
    return {"segments": segments, "runHours": round(secs["run"] / 3600, 2)}


async def fetch_logging(slug: str, limit: int = 100) -> list[dict] | None:
    """Latest rows from the machine's native logging table
    (public.loggingtable_<slug> — the Mitsubishi-logger format written by the
    collector for CNCs and by the MTConnect adapter for the CMM). Rows come
    back newest-first with the native column names ("TIME", VMC1160_CYCLE_1
    style). Returns None when the machine doesn't exist or has no such table
    (only cnc/cmm machines do)."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        m = await conn.fetchrow("SELECT id FROM efactory.machines WHERE slug = $1", slug)
        if m is None:
            return None
        suffix = re.sub(r"[^a-z0-9]+", "_", slug.lower()).strip("_")
        table = f"loggingtable_{suffix}"
        if await conn.fetchval("SELECT to_regclass($1)", f"public.{table}") is None:
            return None
        rows = await conn.fetch(
            f'SELECT * FROM public.{table} ORDER BY "TIME" DESC LIMIT $1', limit
        )
    out = []
    for r in rows:
        d: dict = {}
        for k, v in dict(r).items():
            if hasattr(v, "isoformat"):
                d[k] = v.isoformat()
            elif isinstance(v, Decimal):
                d[k] = float(v)
            else:
                d[k] = v
        out.append(d)
    return out


async def fetch_history(
    slug: str, metric: str, from_: str, to: str, bucket: int = 0,
) -> list[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        machine = await conn.fetchrow(
            "SELECT id FROM efactory.machines WHERE slug = $1", slug
        )
        if machine is None:
            return []

        conditions = ["machine_id = $1"]
        params: list[Any] = [machine["id"]]
        # asyncpg binds timestamptz parameters as datetime objects, not strings.
        if from_:
            params.append(_parse_ts(from_))
            conditions.append(f"ts >= ${len(params)}")
        if to:
            params.append(_parse_ts(to))
            conditions.append(f"ts <= ${len(params)}")

        # bucket > 0: average a NUMERIC metric per bucket-second window in SQL —
        # telemetry can be 1 row/s, far past the 1000-row cap a raw query has.
        if bucket > 0 and metric:
            params.append(metric)
            mp = f"${len(params)}"
            params.append(bucket)
            bp = f"${len(params)}"
            rows = await conn.fetch(
                f"""SELECT to_timestamp(floor(extract(epoch FROM ts) / {bp}) * {bp}) AS ts,
                           avg(NULLIF(coalesce(payload->>{mp}, payload->'metrics'->>{mp}), '')::numeric) AS value
                    FROM efactory.telemetry
                    WHERE {" AND ".join(conditions)}
                    GROUP BY 1 ORDER BY 1 ASC LIMIT 1000""",
                *params,
            )
            return [
                {"ts": r["ts"].isoformat(), "value": float(r["value"])}
                for r in rows if r["value"] is not None
            ]

        rows = await conn.fetch(
            f"""SELECT ts, payload FROM efactory.telemetry
                WHERE {" AND ".join(conditions)}
                ORDER BY ts ASC LIMIT 1000""",
            *params,
        )
        result = []
        for row in rows:
            payload = _parse_jsonb(row["payload"])
            value = payload.get(metric)
            if value is None and metric:
                value = (payload.get("metrics") or {}).get(metric)
            if value is not None:
                result.append({"ts": row["ts"].isoformat(), "value": value})
        return result
