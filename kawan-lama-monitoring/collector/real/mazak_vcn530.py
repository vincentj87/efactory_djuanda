"""
Real-data collector for the Mazak VCN-530C (CNC machining center).
STRUCTURE ONLY — its own process: ``python -m collector.real.mazak_vcn530``.

The run loop, error isolation and DB writes are done; only read_source() (the
machine's real data feed) is left to implement.
"""
import logging

from collector.db import (
    write_cnc_logging,
    write_counts,
    write_machine_status,
    write_oee,
    write_oee_native,
    write_telemetry,
)
from collector.real._base import run_machine
from collector.runner import run

log = logging.getLogger(__name__)

SLUG = "mazak-vcn530"
POLL_S = 1.0

# Flip to True once read_source() below talks to the real machine.
_SOURCE_IMPLEMENTED = False


async def read_source() -> dict | None:
    """Read one sample from the Mazak VCN-530C's real data source.

    TODO: connect to the source (Mitsubishi logger table / OPC-UA / Modbus /
    file drop — not provided yet) and return a dict shaped like::

        {
          "status": "run" | "sb" | "off",
          "rh": float, "ut": float, "kw": float,
          "metrics": {...},                       # CNC telemetry, see mock for shape
          "oee": (availability, performance, quality),   # optional
          "logging": {"prg_main": ..., "clock": ..., "date": ...,
                      "spindle_speed": ..., "cycle": ..., "auto_op": ...,
                      "cutting": ..., "power_on": ...},    # optional native row
          "counts": (ok, ng, part_no, program),   # optional
        }

    Return None to skip this tick; raise to trigger the runner's backoff.
    """
    raise NotImplementedError


async def write(machine_id: int, sample: dict) -> None:
    """Persist one sample to the tables the dashboard reads. Already wired."""
    await write_machine_status(machine_id, sample["status"])
    await write_telemetry(machine_id, {
        "rh": sample.get("rh", 0.0),
        "ut": sample.get("ut", 0.0),
        "kw": sample.get("kw", 0.0),
        "metrics": sample.get("metrics", {}),
    })
    if "oee" in sample:
        a, p, q = sample["oee"]
        await write_oee(machine_id, a, p, q)
        await write_oee_native(SLUG, a, p, q)
    # NOTE: if the Mitsubishi logger already writes public.loggingtable_<slug>
    # directly (USE_MOCK=0 path in RUNNING.md), drop this and derive status/OEE
    # from those rows instead of writing them here.
    if "logging" in sample:
        await write_cnc_logging(SLUG, **sample["logging"])
    if "counts" in sample:
        ok, ng, part_no, program = sample["counts"]
        await write_counts(machine_id, ok, ng, part_no, program)


async def main() -> None:
    await run_machine(
        SLUG, implemented=_SOURCE_IMPLEMENTED,
        read_source=read_source, write=write, interval_s=POLL_S,
    )


if __name__ == "__main__":
    run(main())
