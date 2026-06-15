"""
Real-data collector for the TRUMPF TruBend 5170 (press brake, 170 ton).
STRUCTURE ONLY — its own process: ``python -m collector.real.trubend``.
"""
import logging

from collector.db import write_counts, write_machine_status, write_telemetry
from collector.real._base import run_machine
from collector.runner import run

log = logging.getLogger(__name__)

SLUG = "trubend"
POLL_S = 1.0

# Flip to True once read_source() below talks to the real machine.
_SOURCE_IMPLEMENTED = False


async def read_source() -> dict | None:
    """Read one sample from the TruBend 5170's real data source.

    TODO: connect to the source (TRUMPF controller / PLC tags / OPC-UA — not
    provided yet) and return a dict shaped like::

        {
          "status": "run" | "sb" | "off",
          "rh": float, "ut": float, "kw": float,
          "metrics": {"prog": ..., "part": ..., "tonnage": ..., "tonMax": ...,
                      "angle": ..., "bends": ..., "bendDone": ...,
                      "bentToday": ..., "strokes": ...},
          "counts": (bent_today, 0, part_no, program),    # optional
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
