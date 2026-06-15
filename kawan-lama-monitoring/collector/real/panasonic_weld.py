"""
Real-data collector for the Panasonic Welding Cell (TAWERS, 6-axis robotic weld).
STRUCTURE ONLY — its own process: ``python -m collector.real.panasonic_weld``.
"""
import logging

from collector.db import write_counts, write_machine_status, write_telemetry
from collector.real._base import run_machine
from collector.runner import run

log = logging.getLogger(__name__)

SLUG = "panasonic-weld"
POLL_S = 1.0

# Flip to True once read_source() below talks to the real machine.
_SOURCE_IMPLEMENTED = False


async def read_source() -> dict | None:
    """Read one sample from the Panasonic welding cell's real data source.

    TODO: connect to the source (TAWERS controller / PLC tags / OPC-UA — not
    provided yet) and return a dict shaped like collector/real/fanuc_robot.py
    (robot telemetry: mode, program, cycle, cycles, axes).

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
