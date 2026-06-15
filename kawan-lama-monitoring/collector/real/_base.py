"""
Shared scaffolding for the structure-only real collectors.

A real collector for one machine is just two halves:

  1. ``read_source()``         — connect to the machine and return one parsed
                                 sample. This is the part not provided yet (TODO).
  2. ``write(machine_id, sample)`` — persist that sample to the tables the
                                 dashboard reads. This part is already wired,
                                 per machine, in each module.

``run_machine()`` ties them together with the shared ``serve()`` loop, but stays
idle (one log line, clean exit) while ``implemented`` is False — so you can
launch every real collector before its source exists without error spam. Set the
module's ``_SOURCE_IMPLEMENTED = True`` once ``read_source()`` is real.
"""
import logging
from collections.abc import Awaitable, Callable

from collector.db import get_machine_id
from collector.runner import serve

log = logging.getLogger(__name__)


async def run_machine(
    slug: str,
    *,
    implemented: bool,
    read_source: Callable[[], Awaitable[dict | None]],
    write: Callable[[int, dict], Awaitable[None]],
    interval_s: float,
) -> None:
    machine_id = await get_machine_id(slug)
    if machine_id is None:
        log.error("%s not in machines table — collector aborted", slug)
        return

    if not implemented:
        log.info(
            "%s real collector: STRUCTURE ONLY — implement read_source() and set "
            "_SOURCE_IMPLEMENTED = True to go live (see COLLECTORS.md)",
            slug,
        )
        return

    async def tick() -> None:
        sample = await read_source()
        if sample is not None:
            await write(machine_id, sample)

    await serve(slug, tick, interval_s=interval_s)
