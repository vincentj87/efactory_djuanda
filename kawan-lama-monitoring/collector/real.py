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

import httpx

from collector.machines import Machine
from collector.mtconnect import cmm_configured, parse_mtconnect
from collector.writers import Sample

log = logging.getLogger(__name__)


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
    """Pick the real source for a machine (CMM is live; the rest are stubs)."""
    if machine.kind == "cmm":
        return RealCmm(machine)
    if machine.kind == "energy":
        return RealEnergy(machine)
    return RealStub(machine)
