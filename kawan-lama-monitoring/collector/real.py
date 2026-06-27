"""
Real-data source — live readings from the actual machines, one per machine.

Only the CMM is implemented today (it speaks MTConnect). Every other machine is
a STRUCTURE-ONLY stub: ``implemented = False``, so the gate skips it with one log
line until you wire it up. To bring a machine live:

  1. Find its kind below and fill in ``read()`` so it returns a ``Sample`` shaped
     exactly like the mock does for that kind (copy the relevant block from
     mock.py — same field names, same units).
  2. Set ``implemented = True`` for that kind.

Because real and dummy both return a ``Sample``, you don't touch the database
wiring at all — writers.persist() already knows how to save it.

Sample fields per kind (what your read() should fill):
  cnc    status, rh, ut, kw, metrics{prog,part,tool,rpm,rpmMax,feed,ovr,load,ax,good,total},
         oee=(a,p,q), counts=(good, total-good, part, prog),
         logging={prg_main,clock,date,spindle_speed,cycle,auto_op,cutting,power_on}
  robot  status, rh, ut, kw, metrics{mode,prog,cycle,cycles,payload,reach,speedPct,ax},
         counts=(cycles, 0, "", prog)
  press  status, rh, ut, kw, metrics{prog,part,tonnage,tonMax,angle,bends,bendDone,bentToday,strokes},
         counts=(bentToday, 0, part, prog)
  pack   status, rh, ut, kw, metrics{rate,rateMax,today,target,jamRate,sealTemp},
         counts=(ok, ng, "", "")
  amr    status, rh, ut, kw, metrics{battery,speed,speedMax,payload,payloadMax,mission,missions,dist},
         counts=(missions, 0, "", "")
  energy energy_rows=[(scope, ref, kwh, kw), ...]   (scope is "area" or "machine")
"""
from __future__ import annotations

import logging
import os
from datetime import datetime

import httpx

from collector.db import get_pool, write_edm_logging, write_machine_status, write_nc_status
from collector.machines import Machine
from collector.mtconnect import cmm_configured, parse_mtconnect
from collector.mtconnect_edm import mv1200_configured, parse_mv1200
from collector.mtconnect_mazak import mazak_configured, parse_mazak
from collector.status_nc import NC_MAP
from collector.writers import Sample

log = logging.getLogger(__name__)


def _to_int(v) -> int | None:
    if v is None:
        return None
    try:
        return int(str(v).strip())
    except (ValueError, TypeError):
        return None


def _hms_seconds(hms) -> float:
    """'H:MM:SS' cumulative counter -> seconds (0.0 for blank/garbage)."""
    if not hms:
        return 0.0
    try:
        nums = [int(p) for p in str(hms).strip().split(":")]
    except ValueError:
        return 0.0
    while len(nums) < 3:
        nums.insert(0, 0)
    h, m, s = nums[-3], nums[-2], nums[-1]
    return h * 3600 + m * 60 + s


class RealCmm:
    """Live Mitutoyo CMM via MTConnect — the one implemented real source."""

    def __init__(self, machine: Machine):
        self.machine = machine
        self.url = os.getenv("CMM_MTCONNECT_URL", "http://CMM_AGENT_HOST:5000")
        self.interval_s = int(os.getenv("CMM_POLL_MS", "1000")) / 1000
        self.implemented = os.getenv("CMM_ENABLED", "1") != "0" and cmm_configured(self.url)
        self._client = httpx.AsyncClient(timeout=5) if self.implemented else None
        if not self.implemented:
            log.info(
                "mitutoyo-cmm real: not collecting — set CMM_MTCONNECT_URL to the agent "
                "(currently %s) and CMM_ENABLED=1, or run it in mock mode",
                self.url,
            )

    async def read(self, elapsed: float) -> Sample | None:
        resp = await self._client.get(f"{self.url}/current")
        resp.raise_for_status()
        parsed = parse_mtconnect(resp.text)
        m = parsed.get("metrics", {})
        good = int(m.get("charGood", 0) or 0)
        bad = int(m.get("charBad", 0) or 0)
        return Sample(
            status=parsed.get("status", "sb"),
            rh=parsed.get("rh", 0.0), ut=parsed.get("ut", 0.0), kw=parsed.get("kw", 0.0),
            metrics=m,
            logging=dict(
                execution=str(m.get("exec", "")), mode=str(m.get("mode", "")),
                func_mode=str(m.get("funcMode", "")), program=str(m.get("prog", "")),
                part=str(m.get("part", "")), serial=str(m.get("serial", "")),
                temperature=float(m.get("temp", 0.0) or 0.0),
                char_all=int(m.get("charAll", 0) or 0), char_good=good, char_bad=bad,
                pass_rate=float(m.get("passRate", 0.0) or 0.0),
                start_time=str(m.get("startTime", "")), end_time=str(m.get("endTime", "")),
                error=str(m.get("errorText", "")),
            ),
            counts=(good, bad, str(m.get("part", "")), str(m.get("prog", ""))) if (good or bad) else None,
        )

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()


class RealVmx1020:
    """Live Feeler VMX-1020 straight from public.loggingtable_vmx1020 (the real
    Mitsubishi logger) — NO mock data. Maps the latest logger row to a Sample so
    the floor node, the detail hero tiles, and the snapshot all show real values;
    also mirrors the NC operation-status code into machine_status (run/sb/off via
    persist) and the NC text into machine_nc_status (for the badge/detail text).
    OEE stays owned by collector/oee_vmx1020.py (persist skips OEE for this slug)."""

    implemented = True
    interval_s = 2.0

    def __init__(self, machine: Machine):
        self.machine = machine
        self.rpm_max = int((machine.config or {}).get("rpmMax", 12000))

    async def read(self, elapsed: float) -> Sample | None:
        pool = await get_pool()
        row = await pool.fetchrow(
            'SELECT "TIME", "VMX1020_PrgMain_1", "VMX1020_SpindelSpeed_1", '
            '"VMX1020_CYCLE_1", "VMX1020_AUTO_OP_1", "VMX1020_CUTTING_1", '
            '"VMX1020_POWER_ON_1", "VMX1020_PART_COUNT_1", "VMX1020_NC_RUN_STATUS", '
            '"VMX1020_MON_PW_CSP" '
            'FROM public.loggingtable_vmx1020 ORDER BY "TIME" DESC LIMIT 1'
        )
        if row is None:
            return None

        code = _to_int(row["VMX1020_NC_RUN_STATUS"])
        abbr, label, status = NC_MAP.get(code, ("", "", "sb")) if code is not None else ("", "", "sb")
        if self.machine.id is not None and code is not None and code in NC_MAP:
            await write_nc_status(self.machine.id, code, abbr, label, status)

        rpm = _to_int(row["VMX1020_SpindelSpeed_1"]) or 0
        prog = row["VMX1020_PrgMain_1"] or ""
        part_count = _to_int(row["VMX1020_PART_COUNT_1"]) or 0
        cycle_s = _hms_seconds(row["VMX1020_CYCLE_1"])
        power_s = _hms_seconds(row["VMX1020_POWER_ON_1"])
        kw = float(row["VMX1020_MON_PW_CSP"] or 0.0)

        metrics = {
            "prog": prog, "part": "", "tool": "",
            "rpm": rpm, "rpmMax": self.rpm_max, "feed": 0, "ovr": 100, "load": 0,
            "cycleTime": row["VMX1020_CYCLE_1"] or "",
            "autoOpTime": row["VMX1020_AUTO_OP_1"] or "",
            "cuttingTime": row["VMX1020_CUTTING_1"] or "",
            "powerOnTime": row["VMX1020_POWER_ON_1"] or "",
            "partCount": part_count,
            "ncCode": code, "ncAbbr": abbr, "ncLabel": label,
            "good": part_count, "total": part_count,
            "cmm": "mitutoyo-cmm",
        }
        # rh = cumulative run (cycle) hours; ut = run vs power-on (0..1); kw real.
        rh = round(cycle_s / 3600, 3)
        ut = round(min(1.0, cycle_s / power_s), 4) if power_s > 0 else 0.0
        return Sample(
            status=status, rh=rh, ut=ut, kw=round(kw, 2),
            metrics=metrics, counts=(part_count, 0, "", prog),
        )

    async def aclose(self) -> None:
        pass


class RealVmc1160:
    """Live GUT VMC1160 straight from public.loggingtable_vmc1160 — the real
    Mitsubishi logger. Returns all 13 sensor columns as metrics so the detail
    page mirrors the machine exactly. OEE is approximated from the time counters
    (no CMM for this machine, so quality defaults to 1.0). NC status drives the
    run/sb/off colour via persist() — gut-vmc1160 must NOT be in STATUS_BRIDGE_SLUGS."""

    implemented = True
    interval_s = 2.0

    def __init__(self, machine: Machine):
        self.machine = machine
        self.rpm_max = int((machine.config or {}).get("rpmMax", 10000))

    async def read(self, elapsed: float) -> Sample | None:
        pool = await get_pool()
        row = await pool.fetchrow(
            'SELECT "TIME", "VMC1160_PrgMain_1", '
            '"VMC1160_SpindelSpeed_1", "VMC1160_SPINDEL_SPEED_1", '
            '"VMC1160_CYCLE_1", "VMC1160_AUTO_OP_1", '
            '"VMC1160_CUTTING_1", "VMC1160_POWER_ON_1", '
            '"VMC1160_PART_COUNT_1", "VMC1160_NC_RUN_STATUS", '
            '"VMC1160_PWR_1", '
            '"VMC1160_POSX_1", "VMC1160_POSY_1", "VMC1160_POSZ_1" '
            'FROM public.loggingtable_vmc1160 ORDER BY "TIME" DESC LIMIT 1'
        )
        if row is None:
            return None

        code = _to_int(row["VMC1160_NC_RUN_STATUS"])
        abbr, label, status = NC_MAP.get(code, ("", "", "sb")) if code is not None else ("", "", "sb")
        if self.machine.id is not None and code is not None and code in NC_MAP:
            await write_nc_status(self.machine.id, code, abbr, label, status)

        rpm = _to_int(row["VMC1160_SpindelSpeed_1"]) or 0
        cmd_rpm = _to_int(row["VMC1160_SPINDEL_SPEED_1"]) or 0
        part_count = _to_int(row["VMC1160_PART_COUNT_1"]) or 0
        cycle_s = _hms_seconds(row["VMC1160_CYCLE_1"])
        auto_op_s = _hms_seconds(row["VMC1160_AUTO_OP_1"])
        cutting_s = _hms_seconds(row["VMC1160_CUTTING_1"])
        power_on_s = _hms_seconds(row["VMC1160_POWER_ON_1"])
        kw = float(row["VMC1160_PWR_1"] or 0.0)
        prog = row["VMC1160_PrgMain_1"] or ""

        metrics = {
            "prog": prog, "part": "", "tool": "",
            "rpm": rpm, "rpmMax": self.rpm_max, "cmdRpm": cmd_rpm,
            "feed": 0, "ovr": 100, "load": 0,
            "cycleTime": row["VMC1160_CYCLE_1"] or "",
            "autoOpTime": row["VMC1160_AUTO_OP_1"] or "",
            "cuttingTime": row["VMC1160_CUTTING_1"] or "",
            "powerOnTime": row["VMC1160_POWER_ON_1"] or "",
            "partCount": part_count,
            "ncCode": code, "ncAbbr": abbr, "ncLabel": label,
            "power": round(kw, 2),
            "ax": {
                "X": float(row["VMC1160_POSX_1"] or 0.0),
                "Y": float(row["VMC1160_POSY_1"] or 0.0),
                "Z": float(row["VMC1160_POSZ_1"] or 0.0),
            },
            "good": part_count, "total": part_count,
        }

        rh = round(cycle_s / 3600, 3)
        ut = round(min(1.0, auto_op_s / cycle_s), 4) if cycle_s > 0 else 0.0

        # OEE: availability = auto-op/cycle, performance = cutting/auto-op, quality = 1.0
        a = min(1.0, auto_op_s / cycle_s) if cycle_s > 0 else 0.0
        p = min(1.0, cutting_s / auto_op_s) if auto_op_s > 0 else 0.0
        q = 1.0
        oee_tuple = (round(a, 4), round(p, 4), round(q, 4)) if (a > 0 or p > 0) else None

        return Sample(
            status=status, rh=rh, ut=ut, kw=round(kw, 2),
            metrics=metrics, oee=oee_tuple,
            counts=(part_count, 0, "", prog) if part_count > 0 else None,
        )

    async def aclose(self) -> None:
        pass


class RealMv1200:
    """Live Mitsubishi MV1200S wire-cut EDM via its MTConnect agent (192.168.0.180:5000).

    Decodes all meaningful named registers (s_INFO_*, s_MACHININGPOSITION_*,
    s_ACTIVEPROGRAMHEADER_*) and writes a row to public.loggingtable_mv1200s
    every poll tick so the full history is available in MitsubishiDB.
    Run/standby/off is derived from Availability + axis movement detection."""

    implemented = True

    def __init__(self, machine: Machine):
        self.machine = machine
        self.url = os.getenv("MV1200_MTCONNECT_URL", "http://MV1200_AGENT_HOST:5000").strip()
        self.interval_s = int(os.getenv("MV1200_POLL_MS", "2000")) / 1000
        self.implemented = os.getenv("MV1200_ENABLED", "1") != "0" and mv1200_configured(self.url)
        self._client = httpx.AsyncClient(timeout=5) if self.implemented else None
        self._prev_axes: dict | None = None
        self._run_s = 0.0
        self._ut_ema = 0.0
        if not self.implemented:
            log.info(
                "mv1200 real: not collecting — set MV1200_MTCONNECT_URL to the agent "
                "(currently %s) and MV1200_ENABLED=1, or run it in mock mode",
                self.url,
            )

    async def read(self, elapsed: float) -> Sample | None:
        resp = await self._client.get(f"{self.url}/current")
        resp.raise_for_status()
        parsed = parse_mv1200(resp.text)
        metrics = parsed["metrics"]
        axes = metrics.get("axes") or {}

        if not parsed["available"]:
            status = "off"
        else:
            moving = self._prev_axes is not None and axes != {} and axes != self._prev_axes
            status = "run" if moving else "sb"
        self._prev_axes = axes or self._prev_axes

        if status == "run":
            self._run_s += self.interval_s
        self._ut_ema += 0.05 * ((1.0 if status == "run" else 0.0) - self._ut_ema)

        # Persist all decoded fields to the native logging table.
        if parsed["logging"] is not None:
            try:
                await write_edm_logging(**parsed["logging"])
            except Exception:
                log.exception("mv1200 real: write_edm_logging failed")

        return Sample(
            status=status,
            rh=round(self._run_s / 3600, 3),
            ut=round(self._ut_ema, 4),
            kw=0.0,
            metrics=metrics,
        )

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()


class RealMazakIntegrex:
    """Live Mazak QTE-300MY turning center via its MTConnect agent (192.168.0.160:5000).

    Decodes execution state, spindle RPM/load/temp, part count, tool, accumulated
    time counters (auto-op / cutting / total), and axis positions. OEE is computed
    from the cumulative counters: A=auto/total, P=(parts×idealCycle)/auto, Q=1.0.
    """

    def __init__(self, machine: Machine):
        self.machine = machine
        self.url = os.getenv("MAZAK_INTEGREX_MTCONNECT_URL", "http://MAZAK_AGENT_HOST:5000").strip()
        self.interval_s = int(os.getenv("MAZAK_INTEGREX_POLL_MS", "2000")) / 1000
        self.implemented = os.getenv("MAZAK_INTEGREX_ENABLED", "1") != "0" and mazak_configured(self.url)
        self._client = httpx.AsyncClient(timeout=5) if self.implemented else None
        self.rpm_max = int((machine.config or {}).get("rpmMax", 12000))
        self.ideal_cycle_s = float((machine.config or {}).get("idealCycle", 42.0))
        if not self.implemented:
            log.info(
                "mazak-integrex real: not collecting — set MAZAK_INTEGREX_MTCONNECT_URL to the agent "
                "(currently %s) and MAZAK_INTEGREX_ENABLED=1, or run it in mock mode",
                self.url,
            )

    async def read(self, elapsed: float) -> Sample | None:
        resp = await self._client.get(f"{self.url}/current")
        resp.raise_for_status()
        parsed = parse_mazak(resp.text)
        m = parsed["metrics"]

        auto_s = float(m.pop("_autoSecs", 0.0))
        cut_s = float(m.pop("_cutSecs", 0.0))
        total_s = float(m.pop("_totalSecs", 0.0))

        m["rpmMax"] = self.rpm_max

        part_count = int(m.get("partCount", 0) or 0)
        prog = m.get("prog", "")

        a = min(1.0, auto_s / total_s) if total_s > 0 else 0.0
        p = min(1.0, (part_count * self.ideal_cycle_s) / auto_s) if auto_s > 0 else 0.0
        q = 1.0
        oee = (round(a, 4), round(p, 4), round(q, 4)) if (a > 0 or p > 0) else None

        rh = round(auto_s / 3600, 3)
        ut = round(min(1.0, auto_s / total_s), 4) if total_s > 0 else 0.0

        now = datetime.now()
        return Sample(
            status=parsed["status"],
            rh=rh, ut=ut, kw=0.0,
            metrics=m,
            oee=oee,
            logging=dict(
                prg_main=prog,
                clock=now.strftime("%H:%M:%S"),
                date=now.strftime("%Y-%m-%d"),
                spindle_speed=int(m.get("rpm", 0) or 0),
                cycle=m.get("autoOpTime", "0:00:00"),
                auto_op=m.get("autoOpTime", "0:00:00"),
                cutting=m.get("cuttingTime", "0:00:00"),
                power_on=m.get("powerOnTime", "0:00:00"),
            ),
            counts=(part_count, 0, "", prog) if part_count > 0 else None,
        )

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()


class RealEnergy:
    """Live power meters → energy_rows. STRUCTURE ONLY."""
    implemented = False
    interval_s = 60.0

    def __init__(self, machine: Machine):
        self.machine = machine

    async def read(self, elapsed: float) -> Sample | None:
        # TODO: read the meters (Modbus-TCP / external collector — not provided yet)
        # and return Sample(energy_rows=[("area", "Showroom Bawah", 0.97, 58.2),
        #                                 ("machine", "mazak-vcn530", 0.42, 25.1), ...])
        raise NotImplementedError

    async def aclose(self) -> None:
        pass


class RealStub:
    """A machine whose real source isn't wired yet. The gate skips it."""
    implemented = False
    interval_s = 1.0

    def __init__(self, machine: Machine):
        self.machine = machine

    async def read(self, elapsed: float) -> Sample | None:
        # TODO: talk to the machine and return a Sample for its kind — see the
        # field list in this module's docstring, and copy mock.py for that kind.
        raise NotImplementedError

    async def aclose(self) -> None:
        pass


def make_real(machine: Machine):
    """Pick the real source for a machine."""
    if machine.kind == "cmm":
        return RealCmm(machine)
    if machine.kind == "energy":
        return RealEnergy(machine)
    if machine.slug == "feeler-vmx-1020":
        return RealVmx1020(machine)
    if machine.slug == "gut-vmc1160":
        return RealVmc1160(machine)
    if machine.slug == "mv1200s":
        return RealMv1200(machine)
    if machine.slug == "mazak-integrex":
        return RealMazakIntegrex(machine)
    return RealStub(machine)
