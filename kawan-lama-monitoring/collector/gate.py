"""
The gate — one process, one DB pool, every machine collected here.

It reads the plan (config.py decides real/mock/off per machine), then starts one
async task per machine; all tasks share the single connection pool in db.py.
That's the whole point: instead of one process + one pool per machine (which
exhausted Postgres' connections), there is exactly ONE gate to the database.

Each task is wrapped by serve() (runner.py), so a fault in one machine is
isolated and retried without touching the others. The trade-off versus separate
processes is that if THIS process dies, every feed stops at once.
"""
from __future__ import annotations

import asyncio
import logging
import time

from collector.config import resolve_modes
from collector.db import get_machine_id
from collector.machines import load_machines
from collector.mock import MockSource
from collector.real import make_real
from collector.runner import serve
from collector.writers import Dedupe, persist

log = logging.getLogger(__name__)


def _make_source(machine, mode: str):
    return MockSource(machine) if mode == "mock" else make_real(machine)


async def _run_one(machine, source) -> None:
    """Run one machine forever: read a Sample each tick, persist it."""
    dedupe = Dedupe()
    start = time.monotonic()

    async def tick() -> None:
        elapsed = time.monotonic() - start
        sample = await source.read(elapsed)
        if sample is not None:
            await persist(machine, sample, dedupe, elapsed)

    try:
        await serve(machine.slug, tick, interval_s=source.interval_s)
    finally:
        await source.aclose()


async def run_gate(
    *,
    cli_mode: str | None = None,
    cli_real: str | None = None,
    cli_mock: str | None = None,
    cli_only: str | None = None,
) -> None:
    machines = load_machines()
    modes = resolve_modes(
        [m.slug for m in machines],
        cli_mode=cli_mode, cli_real=cli_real, cli_mock=cli_mock, cli_only=cli_only,
    )

    tasks = []
    n = {"mock": 0, "real": 0, "off": 0, "skipped": 0}
    for m in machines:
        mode = modes[m.slug]
        if mode == "off":
            n["off"] += 1
            continue

        # Resolve the DB id once (energy writes by scope/ref, not machine_id).
        if m.kind != "energy":
            m.id = await get_machine_id(m.slug)
            if m.id is None:
                log.error("%s: not in efactory.machines — skipped (did you run db/seed.py?)", m.slug)
                n["skipped"] += 1
                continue

        source = _make_source(m, mode)
        if not source.implemented:
            log.warning("%s real: structure only — not started (implement it in collector/real.py)", m.slug)
            n["skipped"] += 1
            continue

        n[mode] += 1
        log.info("%s -> %s", m.slug, mode)
        tasks.append(asyncio.create_task(_run_one(m, source), name=m.slug))

    log.info(
        "collector gate: one process / one DB pool - %d real, %d mock, %d off, %d skipped",
        n["real"], n["mock"], n["off"], n["skipped"],
    )
    if not tasks:
        log.warning("collector gate: nothing to run — check your COLLECTOR_* settings (try --list)")
        return
    await asyncio.gather(*tasks, return_exceptions=True)
