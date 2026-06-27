"""
The Sample shape + the ONE function that saves a reading to the database.

Both data sources (mock.py and real.py) produce a ``Sample`` — a plain bag of
"here is the latest reading for this machine". ``persist()`` is the only place
that turns a Sample into database rows, so dummy and live data are stored exactly
the same way and there's a single spot to change if the schema ever moves.

A Sample only fills the fields that apply to its machine kind:
  - every machine:  status, rh, ut, kw, metrics
  - cnc:            + oee (a, p, q)  + logging (native CNC row)  + counts
  - cmm:            + logging (native CMM row)                   + counts
  - robot/press/pack/amr: + counts
  - energy:         energy_rows  (and nothing else)
"""
from __future__ import annotations

from dataclasses import dataclass, field

from collector.config import OEE_BRIDGE_SLUG, STATUS_BRIDGE_SLUGS
from collector.db import (
    write_cmm_logging,
    write_cnc_logging,
    write_counts,
    write_energy,
    write_machine_status,
    write_oee,
    write_oee_native,
    write_telemetry,
)

# Minimum seconds between production_counts rows per machine — keeps the table
# lean for chatty counters (e.g. the packaging line's per-tick output).
COUNTS_MIN_S = 5.0


@dataclass
class Sample:
    """One reading from a machine, ready to be saved. See module docstring."""
    status: str = "sb"                       # "run" | "sb" | "off"
    rh: float = 0.0                           # runtime hours
    ut: float = 0.0                           # utilization %
    kw: float = 0.0                           # power draw
    metrics: dict = field(default_factory=dict)
    oee: tuple[float, float, float] | None = None        # (availability, performance, quality)
    logging: dict | None = None                          # kwargs for write_cnc_logging / write_cmm_logging
    counts: tuple[int, int, str, str] | None = None      # (ok, ng, part_no, program)
    energy_rows: list[tuple[str, str, float, float]] | None = None  # energy only: (scope, ref, kwh, kw)


@dataclass
class Dedupe:
    """Per-machine memory so we only write status/counts when they change.

    Writing machine_status every tick would bloat the table and break the
    runtime split the dashboard derives from it; counts are also throttled by
    COUNTS_MIN_S so fast counters don't spam the table.
    """
    prev_status: str | None = None
    prev_counts: tuple[int, int] | None = None
    last_counts_t: float = -COUNTS_MIN_S


async def persist(machine, sample: Sample, dedupe: Dedupe, elapsed: float) -> None:
    """Save one Sample to the tables the dashboard reads (the only write path)."""
    # Energy is special: it isn't one machine, just rows of meter readings.
    if machine.kind == "energy":
        for scope, ref, kwh, kw in sample.energy_rows or []:
            await write_energy(scope, ref, round(kwh, 4), round(kw, 2))
        return

    mid = machine.id

    # OEE + native OEE row (CNC). Written before telemetry so the snapshot the
    # telemetry NOTIFY pushes to the dashboard already reflects it. The bridged
    # demo slug is skipped: its OEE comes from the real VMX1020 compute
    # (collector/oee_vmx1020.py), not the mock — see OEE_BRIDGE_SLUG.
    if sample.oee is not None and machine.slug != OEE_BRIDGE_SLUG:
        a, p, q = sample.oee
        await write_oee(mid, a, p, q)
        await write_oee_native(machine.slug, a, p, q)

    # Native logger row (public.loggingtable_<slug>), one sample per tick.
    if sample.logging is not None:
        if machine.kind == "cnc":
            await write_cnc_logging(machine.slug, **sample.logging)
        elif machine.kind == "cmm":
            await write_cmm_logging(machine.slug, **sample.logging)

    # Normalized OK/NG stream, only on change and at most every COUNTS_MIN_S.
    if sample.counts is not None:
        ok, ng, part_no, program = sample.counts
        if (ok, ng) != dedupe.prev_counts and elapsed - dedupe.last_counts_t >= COUNTS_MIN_S:
            await write_counts(mid, ok, ng, part_no, program)
            dedupe.prev_counts = (ok, ng)
            dedupe.last_counts_t = elapsed

    await write_telemetry(mid, {
        "rh": sample.rh, "ut": sample.ut, "kw": sample.kw, "metrics": sample.metrics,
    })

    # Status: skip entirely for slugs whose status is bridged from the real NC
    # run-status (collector/status_nc.py owns machine_status for them), so the
    # mock's run↔sb cycle doesn't overwrite the live value — same idea as the
    # OEE_BRIDGE_SLUG skip above.
    if machine.slug not in STATUS_BRIDGE_SLUGS and sample.status != dedupe.prev_status:
        await write_machine_status(mid, sample.status)
        dedupe.prev_status = sample.status
