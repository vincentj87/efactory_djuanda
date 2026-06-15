"""
Mock telemetry writer — active when USE_MOCK=1.
Writes machine_status + telemetry for all 9 machines every TICK_S seconds.
DB triggers fire NOTIFY on each write → live WebSocket push automatically.
"""
import asyncio
import json
import logging
import math
import os
import random
import time
from dataclasses import dataclass, field
from pathlib import Path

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

log = logging.getLogger(__name__)

TICK_S = 2.0

_SEED = (
    Path(__file__).parent.parent.parent.parent
    / "design_handoff_machine_monitoring"
    / "machines.seed.json"
)


# ── per-machine mutable state ─────────────────────────────────────────────────

@dataclass
class _S:
    status: str = "run"
    ticks_in_status: int = 0
    good: int = 0
    total: int = 0
    cycles: int = 0
    missions: int = 0
    dist: float = 0.0
    battery: float = 90.0
    today_pack: int = 0
    bent_today: int = 0
    strokes: int = 0
    bend_done: int = 0
    next_part_at: float = 0.0   # elapsed seconds at which to credit next good part
    # OEE running estimates (EMA-smoothed so the donut drifts instead of jumping)
    avail_ema: float = 0.90
    perf_ema: float = 0.82
    qual_ema: float = 0.96
    # CNC cumulative hour counters (seconds) for the native logging tables —
    # the real logger reports these as lifetime "H:MM:SS" strings (vmc1160).
    cycle_s: float = 0.0
    auto_op_s: float = 0.0
    cutting_s: float = 0.0
    power_on_s: float = 0.0


def _hms(seconds: float) -> str:
    """Format like the real logger's counters: '125:27:57' (hours unpadded)."""
    s = int(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def _cycle_status(s: _S, run_ticks: int = 60, sb_ticks: int = 8) -> None:
    """Advance state machine: run_ticks of run → sb_ticks of sb → repeat."""
    s.ticks_in_status += 1
    limit = run_ticks if s.status == "run" else sb_ticks
    if s.ticks_in_status >= limit:
        s.status = "sb" if s.status == "run" else "run"
        s.ticks_in_status = 0


# ── kind-specific payload builders ───────────────────────────────────────────

def _cnc(m: dict, s: _S, t: float) -> tuple[str, dict]:
    cfg = m["config"]
    slug = m["slug"]
    rpmMax = cfg.get("rpmMax", 10000)
    cycle = cfg.get("idealCycle", 36.0)
    running = s.status == "run"

    # Increment production on each ideal-cycle boundary
    if running and t >= s.next_part_at:
        s.total += 1
        if random.random() < 0.97:
            s.good += 1
        s.next_part_at = t + cycle

    rpm  = round(rpmMax * random.uniform(0.30, 0.72), 0) if running else 0.0
    feed = round(random.uniform(800, 4200), 1)            if running else 0.0
    h    = abs(hash(slug))
    ax: dict = {
        "X": round(120 * math.sin(t / 14.0 + h % 5), 3),
        "Y": round( 80 * math.cos(t / 11.0 + h % 4), 3),
        "Z": round(-150 * abs(math.sin(t / 9.0)) + random.uniform(-0.5, 0.5), 3),
    }
    if slug == "mazak-integrex":
        ax["B"] = round(45 * math.sin(t / 22.0), 3)
        ax["C"] = round(180 * math.cos(t / 19.0), 3)

    metrics: dict = {
        "prog": f"O{h % 9000 + 1000:04d}",
        "part": f"KL-{slug[:3].upper()}-001",
        "tool": f"T{random.randint(1, 24):02d}",
        "rpm": rpm, "rpmMax": rpmMax,
        "feed": feed, "ovr": 100,
        "load": round(random.uniform(22, 72), 1) if running else 0.0,
        "ax": ax,
        "good": s.good, "total": s.total,
    }
    if slug == "gut-feeler":
        metrics["cmm"] = "mitutoyo-cmm"

    kw = round(rpmMax / 10000 * 38 * random.uniform(0.70, 1.10), 2) if running else round(random.uniform(1, 3), 2)
    ut = round(random.uniform(78, 92), 1) if running else round(random.uniform(0, 5), 1)
    return s.status, {"rh": round(t / 3600, 3), "ut": ut, "kw": kw, "metrics": metrics}


def _oee_for_cnc(s: _S, payload: dict, running: bool) -> tuple[float, float, float]:
    """Derive live A / P / Q for a CNC machine from its current telemetry.

    Each component is EMA-smoothed on the machine state so OEE drifts realistically
    as the machine cycles run ↔ standby, rather than snapping between values.
    """
    metrics = payload.get("metrics", {})
    good = metrics.get("good", 0)
    total = metrics.get("total", 0)
    load = metrics.get("load", 0.0)

    # Quality: good / total once we have parts, with a small sensor-style wobble.
    q_inst = (good / total) if total > 0 else s.qual_ema
    q_inst = min(0.999, q_inst + random.uniform(-0.004, 0.004))

    # Availability is a "today so far" figure, not an instantaneous on/off — it
    # eases toward a healthy band while running and dips modestly in standby, so
    # the donut drifts within ~0.82–0.93 instead of crashing red on every pause.
    a_inst = (0.93 if running else 0.82) + random.uniform(-0.02, 0.02)

    # Performance: spindle load maps onto a 0.70–0.99 speed-vs-ideal band when
    # running; hold the last estimate while idle so it doesn't crater.
    if running:
        p_inst = 0.70 + (max(0.0, min(100.0, load)) / 100.0) * 0.30
        p_inst = min(0.99, max(0.0, p_inst + random.uniform(-0.03, 0.03)))
    else:
        p_inst = s.perf_ema

    a = 0.05
    s.avail_ema += a * (a_inst - s.avail_ema)
    s.perf_ema += a * (p_inst - s.perf_ema)
    s.qual_ema += a * (q_inst - s.qual_ema)

    return (
        round(min(0.99, max(0.0, s.avail_ema)), 4),
        round(min(0.99, max(0.0, s.perf_ema)), 4),
        round(min(0.999, max(0.0, s.qual_ema)), 4),
    )


def _cmm(_m: dict, s: _S, t: float) -> tuple[str, dict]:
    """Mock CMM in the exact shape of the real MTConnect /current stream
    (see collector/adapters/sample_mtconnect.xml): a ~40 s measurement run
    (ACTIVE) followed by ~20 s idle, characteristic counts growing as the
    probe works through the part."""
    cycle = 60.0
    phase = t % cycle
    measuring = phase < 40.0
    char_all = min(12, int(phase / 3.5) + 1) if measuring else 12
    char_bad = 1 if (int(t / cycle) % 5 == 4 and char_all >= 8) else 0
    char_good = max(0, char_all - char_bad)

    now = time.time()
    start = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - phase))
    end = "" if measuring else \
        time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - (phase - 40.0)))

    metrics = {
        "exec": "ACTIVE" if measuring else "READY",
        "mode": "AUTOMATIC",
        "funcMode": "PRODUCTION",
        "prog": "4 AXIS BLADE NG - 1",
        "part": "4 AXIS BLADE NG - 1",
        "serial": f"{12340 + int(t / cycle):06d}",
        "temp": round(22.5 + 0.2 * math.sin(t / 300.0) + random.uniform(-0.03, 0.03), 3),
        "charAll": char_all, "charGood": char_good, "charBad": char_bad,
        "passRate": round(char_good / char_all * 100.0, 1) if char_all else 0.0,
        "startTime": start, "endTime": end,
        "errorText": "", "condition": "Normal",
    }
    # Like the real adapter: the agent publishes no runtime/utilization/power.
    payload = {"rh": 0.0, "ut": 0.0, "kw": 0.0, "metrics": metrics}
    return ("run" if measuring else "sb"), payload


def _robot(m: dict, s: _S, t: float) -> tuple[str, dict]:
    cfg = m["config"]
    running = s.status == "run"
    if running:
        s.cycles = int(t / 8.5)

    prog = "WELD_SEQ_03" if m["slug"] == "panasonic-weld" else "PALLETIZE_01"
    metrics = {
        "mode": "AUTO" if running else "HOLD",
        "prog": prog,
        "cycle": round(8.5 + random.uniform(-0.4, 0.6), 2),
        "payload": round(cfg.get("payloadMax", 10) * random.uniform(0.3, 0.75), 1),
        "payloadMax": cfg.get("payloadMax", 10),
        "reach": cfg.get("reach", 1.5),
        "speedPct": round(random.uniform(72, 98), 1) if running else 0.0,
        "cycles": s.cycles,
        "ax": {f"J{i}": round(random.uniform(-150, 150), 2) for i in range(1, 7)},
    }
    kw = round(12.0 * random.uniform(0.85, 1.10), 2) if running else 1.5
    return s.status, {"rh": round(t / 3600, 3), "ut": 83.0, "kw": kw, "metrics": metrics}


def _press(m: dict, s: _S, t: float) -> tuple[str, dict]:
    cfg = m["config"]
    tonMax = cfg.get("tonMax", 170)
    running = s.status == "run"
    if running:
        s.strokes    = int(t / 3.5)
        s.bent_today = s.strokes // 4
        s.bend_done  = s.strokes % 4

    metrics = {
        "prog": "PB-BRACKET-A", "part": "KL-BRACKET-001",
        "tonnage":   round(tonMax * random.uniform(0.52, 0.72), 1) if running else 0.0,
        "tonMax":    tonMax, "angle": -90.0,
        "bends":     4, "bendDone": s.bend_done,
        "bentToday": s.bent_today, "strokes": s.strokes,
    }
    kw = round(tonMax * 0.28 * random.uniform(0.85, 1.10), 2) if running else 2.0
    return s.status, {"rh": round(t / 3600, 3), "ut": 76.0, "kw": kw, "metrics": metrics}


def _pack(m: dict, s: _S, t: float) -> tuple[str, dict]:
    cfg = m["config"]
    rateMax = cfg.get("rateMax", 42)
    target  = cfg.get("target", 240)
    running = s.status == "run"
    rate    = round(rateMax * random.uniform(0.84, 0.96), 1) if running else 0.0
    if running:
        s.today_pack = int(t / 60 * rate)

    metrics = {
        "rate": rate, "rateMax": rateMax,
        "today": s.today_pack, "target": target,
        "jamRate": round(random.uniform(0.4, 2.2), 2),
        "sealTemp": round(180 + random.uniform(-4, 6), 1),
    }
    kw = round(14.0 * random.uniform(0.88, 1.10), 2) if running else 1.2
    return s.status, {"rh": round(t / 3600, 3), "ut": 91.0, "kw": kw, "metrics": metrics}


def _amr(m: dict, s: _S, t: float) -> tuple[str, dict]:
    cfg      = m["config"]
    speedMax = cfg.get("speedMax", 1.5)
    s.battery = max(15.0, 90.0 - t / 3600 * 3.5)
    s.dist    = round(t * speedMax * 0.65, 1)
    s.missions = int(t / 120)

    routes = ["DELIVERY-A1", "RETURN-BASE", "DELIVERY-B2",
              "STAGING-AREA", "DELIVERY-C1", "CHARGING-DOCK"]
    status = "off" if s.battery < 18 else "run"
    metrics = {
        "battery":    round(s.battery, 1),
        "speed":      round(speedMax * random.uniform(0.45, 0.80), 2),
        "speedMax":   speedMax,
        "payload":    round(cfg.get("payloadMax", 300) * random.uniform(0.2, 0.65), 0),
        "payloadMax": cfg.get("payloadMax", 300),
        "mission":    routes[s.missions % len(routes)],
        "missions":   s.missions,
        "dist":       s.dist,
    }
    kw = round(3.0 * random.uniform(0.80, 1.15), 2)
    return status, {"rh": round(t / 3600, 3), "ut": 65.0, "kw": kw, "metrics": metrics}


_BUILDERS = {
    "cnc": _cnc, "cmm": _cmm, "robot": _robot,
    "press": _press, "pack": _pack, "amr": _amr,
}

# Minimum seconds between production_counts rows per machine (keeps the table
# lean for chatty counters like the packaging line's per-tick output).
COUNTS_MIN_S = 5.0


def _counts_for(kind: str, s: _S, payload: dict) -> tuple[int, int, str, str] | None:
    """Cumulative (ok, ng, part_no, program) for the normalized counts stream.

    Every kind maps its own notion of output onto the same OK/NG shape — see
    the production_counts comment in db/schema.sql for the per-kind meaning.
    """
    pm = payload.get("metrics", {})
    if kind == "cnc":
        return s.good, max(0, s.total - s.good), pm.get("part", ""), pm.get("prog", "")
    if kind == "cmm":
        # Same stream the real MTConnect adapter feeds: characteristics
        # in / out of tolerance for the current part.
        return pm.get("charGood", 0), pm.get("charBad", 0), pm.get("part", ""), pm.get("prog", "")
    if kind == "robot":
        return s.cycles, 0, "", pm.get("prog", "")
    if kind == "press":
        return s.bent_today, 0, pm.get("part", ""), pm.get("prog", "")
    if kind == "pack":
        ng = int(round(s.today_pack * float(pm.get("jamRate", 0.0)) / 100.0))
        return max(0, s.today_pack - ng), ng, "", ""
    if kind == "amr":
        return s.missions, 0, "", ""
    return None


# ── main coroutine ────────────────────────────────────────────────────────────

async def poll_mock() -> None:
    machines: list[dict] = json.loads(_SEED.read_text(encoding="utf-8"))["machines"]

    # When the real MTConnect collector is active it owns mitutoyo-cmm's rows;
    # mocking it too would interleave fake data with the live feed.
    from collector.adapters.mtconnect import _cmm_configured
    cmm_url = os.getenv("CMM_MTCONNECT_URL", "http://CMM_AGENT_HOST:5000")
    if os.getenv("CMM_ENABLED", "1") != "0" and _cmm_configured(cmm_url):
        machines = [m for m in machines if m["slug"] != "mitutoyo-cmm"]
        log.info("mock_writer: mitutoyo-cmm excluded — real CMM collector is active")

    id_map: dict[str, int] = {}
    for m in machines:
        mid = await get_machine_id(m["slug"])
        if mid is None:
            log.error("mock_writer: slug %s missing from DB", m["slug"])
        else:
            id_map[m["slug"]] = mid

    states: dict[str, _S] = {}
    for m in machines:
        g = random.randint(15, 80)
        states[m["slug"]] = _S(
            good=g, total=g + random.randint(0, 4),
            cycles=random.randint(50, 250),
            battery=random.uniform(72, 95),
            today_pack=random.randint(80, 200),
            bent_today=random.randint(25, 100),
            strokes=random.randint(120, 500),
        )
        states[m["slug"]].ticks_in_status = random.randint(0, 59)
        if m["kind"] == "cnc":
            # Plausible lifetime counters so the native logging tables start
            # in the same ballpark as the real machines (e.g. 125:27:57).
            st = states[m["slug"]]
            st.power_on_s = random.uniform(90, 160) * 3600
            st.auto_op_s  = st.power_on_s * random.uniform(0.50, 0.70)
            st.cycle_s    = random.uniform(2, 6) * 3600
            st.cutting_s  = st.cycle_s * random.uniform(0.96, 0.995)

    prev_status: dict[str, str] = {}
    prev_counts: dict[str, tuple[int, int]] = {}  # last (ok, ng) written per machine
    last_counts_t: dict[str, float] = {}          # elapsed secs of that write
    start = time.monotonic()

    log.info("mock_writer: started for %d machines (TICK_S=%.1f)", len(id_map), TICK_S)

    while True:
        elapsed = time.monotonic() - start

        for m in machines:
            slug = m["slug"]
            if slug not in id_map:
                continue
            s = states[slug]

            if m["kind"] != "cmm":        # CMM always runs; others cycle run↔sb
                _cycle_status(s)

            builder = _BUILDERS.get(m["kind"])
            if builder is None:
                continue

            status, payload = builder(m, s, elapsed)
            machine_id = id_map[slug]

            # CNC machines carry an OEE interval; write it before telemetry so the
            # live snapshot pushed by the telemetry NOTIFY already reflects it.
            if m["kind"] == "cnc":
                a, p, q = _oee_for_cnc(s, payload, status == "run")
                await write_oee(machine_id, a, p, q)
                await write_oee_native(slug, a, p, q)

                # Native logger row (public.loggingtable_<slug>), one sample per
                # tick like the real Mitsubishi logger. Counters accumulate:
                # power-on always, cycle/auto-op while running, cutting while
                # the spindle is actually loaded.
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
                    cycle=_hms(s.cycle_s),
                    auto_op=_hms(s.auto_op_s),
                    cutting=_hms(s.cutting_s),
                    power_on=_hms(s.power_on_s),
                )

            # CMM: native logger row, one sample per tick — identical column
            # set to what the real MTConnect collector writes.
            elif m["kind"] == "cmm":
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

            # Every kind feeds the same normalized OK/NG stream (production_counts);
            # written before telemetry so the NOTIFY-pushed snapshot sees it.
            counts = _counts_for(m["kind"], s, payload)
            if counts is not None:
                ok, ng, part_no, prog = counts
                if (ok, ng) != prev_counts.get(slug) and \
                        elapsed - last_counts_t.get(slug, -COUNTS_MIN_S) >= COUNTS_MIN_S:
                    await write_counts(machine_id, ok, ng, part_no, prog)
                    prev_counts[slug] = (ok, ng)
                    last_counts_t[slug] = elapsed

            await write_telemetry(machine_id, payload)

            if status != prev_status.get(slug):
                await write_machine_status(machine_id, status)
                prev_status[slug] = status
                log.debug("mock_writer: %s → %s", slug, status)

        await asyncio.sleep(TICK_S)
