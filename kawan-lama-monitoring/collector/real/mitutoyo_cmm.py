"""
Real-data collector for the Mitutoyo Crysta-Apex S CMM (MTConnect).

This is the ONE fully-implemented real collector — the only machine whose real
source already exists. Run it as its own process::

    python -m collector.real.mitutoyo_cmm

It polls <CMM_MTCONNECT_URL>/current each tick and writes machine_status,
telemetry, production_counts and the native public.loggingtable_mitutoyo_cmm row.
The XML parsing lives in collector/adapters/mtconnect.py (parse_mtconnect) and is
reused here unchanged; this module just drives it through the shared serve() loop
so the CMM is isolated like every other machine.

Use this file as the worked example when implementing the structure-only
collectors for the other machines.
"""
import logging
import os

import httpx

from collector.adapters.mtconnect import _cmm_configured, parse_mtconnect
from collector.db import (
    get_machine_id,
    write_cmm_logging,
    write_counts,
    write_machine_status,
    write_telemetry,
)
from collector.runner import run, serve

log = logging.getLogger(__name__)

SLUG = "mitutoyo-cmm"


async def main() -> None:
    url = os.getenv("CMM_MTCONNECT_URL", "http://CMM_AGENT_HOST:5000")
    poll_ms = int(os.getenv("CMM_POLL_MS", "1000"))

    if os.getenv("CMM_ENABLED", "1") == "0":
        log.info("CMM collector disabled via CMM_ENABLED=0")
        return
    if not _cmm_configured(url):
        log.info("CMM MTConnect URL not configured (%s) — collector disabled", url)
        return

    machine_id = await get_machine_id(SLUG)
    if machine_id is None:
        log.error("%s not in machines table — collector aborted", SLUG)
        return

    client = httpx.AsyncClient(timeout=5)
    last_counts: tuple[int, int] | None = None  # last (good, bad) written

    async def tick() -> None:
        nonlocal last_counts
        resp = await client.get(f"{url}/current")
        resp.raise_for_status()
        parsed = parse_mtconnect(resp.text)

        status = parsed.get("status", "sb")
        metrics = parsed.get("metrics", {})

        await write_machine_status(machine_id, status)
        await write_telemetry(machine_id, {
            "rh": parsed.get("rh", 0.0),
            "ut": parsed.get("ut", 0.0),
            "kw": parsed.get("kw", 0.0),
            "metrics": metrics,
        })
        await write_cmm_logging(
            SLUG,
            execution=str(metrics.get("exec", "")),
            mode=str(metrics.get("mode", "")),
            func_mode=str(metrics.get("funcMode", "")),
            program=str(metrics.get("prog", "")),
            part=str(metrics.get("part", "")),
            serial=str(metrics.get("serial", "")),
            temperature=float(metrics.get("temp", 0.0) or 0.0),
            char_all=int(metrics.get("charAll", 0) or 0),
            char_good=int(metrics.get("charGood", 0) or 0),
            char_bad=int(metrics.get("charBad", 0) or 0),
            pass_rate=float(metrics.get("passRate", 0.0) or 0.0),
            start_time=str(metrics.get("startTime", "")),
            end_time=str(metrics.get("endTime", "")),
            error=str(metrics.get("errorText", "")),
        )

        good = int(metrics.get("charGood", 0) or 0)
        bad = int(metrics.get("charBad", 0) or 0)
        if (good or bad) and (good, bad) != last_counts:
            await write_counts(
                machine_id, good, bad,
                str(metrics.get("part", "")), str(metrics.get("prog", "")),
            )
            last_counts = (good, bad)

    try:
        await serve(SLUG, tick, interval_s=poll_ms / 1000)
    finally:
        await client.aclose()


if __name__ == "__main__":
    run(main())
