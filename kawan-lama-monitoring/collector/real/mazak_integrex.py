"""
Real-data collector for the Mazak Integrex i-200S (5-axis mill-turn CNC).
STRUCTURE ONLY — its own process: ``python -m collector.real.mazak_integrex``.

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

SLUG = "mazak-integrex"
POLL_S = 1.0

# Flip to True once read_source() below talks to the real machine.
_SOURCE_IMPLEMENTED = False


async def read_source() -> dict | None:
    """Read one sample from the Mazak Integrex i-200S's real data source.

    TODO: connect to the source (Mitsubishi logger table / OPC-UA / Modbus /
    file drop — not provided yet) and return a dict shaped like the one in
    collector/real/mazak_vcn530.py. The Integrex adds B/C rotary axes, so include
    them under metrics["ax"].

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
