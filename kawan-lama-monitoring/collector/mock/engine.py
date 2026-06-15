"""
Single-machine dummy-data engine.

Drives ONE machine's mock telemetry, reusing the per-kind builders, state and
helpers from collector/adapters/mock_writer.py — so the dummy data each machine
produces is identical to the old combined mock_writer, just split into its own
process. Each collector/mock/<machine>.py is a 2-line wrapper around main().
"""
import json
import logging
import os
import random
import time

from collector.adapters.mock_writer import (
    COUNTS_MIN_S,
    TICK_S,
    _BUILDERS,
    _S,
    _SEED,
    _counts_for,
    _cycle_status,
    _hms,
    _oee_for_cnc,
)
from collector.db import (
    get_machine_id,
    write_cmm_logging,
    write_cnc_logging,
    write_counts,
    write_machine_status,
    write_oee,
    write_oee_native,
    write_telemetry,
)
from collector.runner import run, serve

log = logging.getLogger(__name__)


def _load_machine(slug: str) -> dict | None:
    machines = json.loads(_SEED.read_text(encoding="utf-8"))["machines"]
    return next((m for m in machines if m["slug"] == slug), None)


def _init_state(m: dict) -> _S:
    """Same per-machine random seed-state mock_writer.poll_mock() builds."""
    g = random.randint(15, 80)
    s = _S(
        good=g, total=g + random.randint(0, 4),
        cycles=random.randint(50, 250),
        battery=random.uniform(72, 95),
        today_pack=random.randint(80, 200),
        bent_today=random.randint(25, 100),
        strokes=random.randint(120, 500),
    )
    s.ticks_in_status = random.randint(0, 59)
    if m["kind"] == "cnc":
        s.power_on_s = random.uniform(90, 160) * 3600
        s.auto_op_s = s.power_on_s * random.uniform(0.50, 0.70)
        s.cycle_s = random.uniform(2, 6) * 3600
        s.cutting_s = s.cycle_s * random.uniform(0.96, 0.995)
    return s


def _cmm_yields_to_real() -> bool:
    """The CMM mock steps aside when a real MTConnect agent is configured, so the
    two never interleave fake and live rows for mitutoyo-cmm."""
    from collector.adapters.mtconnect import _cmm_configured
    url = os.getenv("CMM_MTCONNECT_URL", "http://CMM_AGENT_HOST:5000")
    return os.getenv("CMM_ENABLED", "1") != "0" and _cmm_configured(url)


async def _run_one(m: dict) -> None:
    slug = m["slug"]
    kind = m["kind"]

    if slug == "mitutoyo-cmm" and _cmm_yields_to_real():
        log.info("mock %s: real CMM collector is active — dummy feed disabled", slug)
        return

    machine_id = await get_machine_id(slug)
    if machine_id is None:
        log.error("mock %s: slug missing from DB", slug)
        return

    builder = _BUILDERS.get(kind)
    if builder is None:
        log.error("mock %s: no builder for kind %s", slug, kind)
        return

    s = _init_state(m)
    start = time.monotonic()
    prev_status: str | None = None
    prev_counts: tuple[int, int] | None = None
    last_counts_t = -COUNTS_MIN_S

    async def tick() -> None:
        nonlocal prev_status, prev_counts, last_counts_t
        elapsed = time.monotonic() - start

        if kind != "cmm":            # CMM always runs; others cycle run↔sb
            _cycle_status(s)
        status, payload = builder(m, s, elapsed)

        if kind == "cnc":
            a, p, q = _oee_for_cnc(s, payload, status == "run")
            await write_oee(machine_id, a, p, q)
            await write_oee_native(slug, a, p, q)
            pm = payload.get("metrics", {})
            s.power_on_s += TICK_S
            if status == "run":
                s.auto_op_s += TICK_S
                s.cycle_s += TICK_S
                if pm.get("load", 0.0) > 25:
                    s.cutting_s += TICK_S
            now = time.localtime()
            await write_cnc_logging(
                slug,
                prg_main=f"{pm.get('prog', '')}.NC",
                clock=time.strftime("%H:%M:%S", now),
                date=time.strftime("%Y.%m.%d", now),
                spindle_speed=int(pm.get("rpm", 0)),
                cycle=_hms(s.cycle_s), auto_op=_hms(s.auto_op_s),
                cutting=_hms(s.cutting_s), power_on=_hms(s.power_on_s),
            )
        elif kind == "cmm":
            pm = payload.get("metrics", {})
            await write_cmm_logging(
                slug,
                execution=str(pm.get("exec", "")),
                mode=str(pm.get("mode", "")),
                func_mode=str(pm.get("funcMode", "")),
                program=str(pm.get("prog", "")),
                part=str(pm.get("part", "")),
                serial=str(pm.get("serial", "")),
                temperature=float(pm.get("temp", 0.0)),
                char_all=int(pm.get("charAll", 0)),
                char_good=int(pm.get("charGood", 0)),
                char_bad=int(pm.get("charBad", 0)),
                pass_rate=float(pm.get("passRate", 0.0)),
                start_time=str(pm.get("startTime", "")),
                end_time=str(pm.get("endTime", "")),
                error=str(pm.get("errorText", "")),
            )

        counts = _counts_for(kind, s, payload)
        if counts is not None:
            ok, ng, part_no, prog = counts
            if (ok, ng) != prev_counts and elapsed - last_counts_t >= COUNTS_MIN_S:
                await write_counts(machine_id, ok, ng, part_no, prog)
                prev_counts = (ok, ng)
                last_counts_t = elapsed

        await write_telemetry(machine_id, payload)

        if status != prev_status:
            await write_machine_status(machine_id, status)
            prev_status = status

    await serve(slug, tick, interval_s=TICK_S)


async def _main(slug: str) -> None:
    m = _load_machine(slug)
    if m is None:
        log.error("mock: slug %s not found in seed", slug)
        return
    await _run_one(m)


def main(slug: str) -> None:
    """Entrypoint for each collector/mock/<machine>.py program."""
    run(_main(slug))
