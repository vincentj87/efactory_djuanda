"""
Real-data energy collector (area + per-machine kW/kWh).
STRUCTURE ONLY — its own process: ``python -m collector.real.energy``.

Unlike the machine collectors this one is not tied to a single machine: it reads
the power meters and writes efactory.energy_readings for both area scopes
("Office Area", "Showroom Atas", "Showroom Bawah") and per-machine scopes.
"""
import logging

from collector.db import write_energy
from collector.runner import run, serve

log = logging.getLogger(__name__)

POLL_S = 60.0  # energy is a slow signal; match the mock's 60 s cadence

# Flip to True once read_meters() below talks to the real power meters.
_SOURCE_IMPLEMENTED = False


async def read_meters() -> list[tuple[str, str, float, float]] | None:
    """Read the power meters and return rows of (scope, ref, kwh, kw).

    TODO: connect to the real meters (Modbus-TCP energy meters / external
    collector — not provided yet) and return e.g.::

        [("area", "Showroom Bawah", 0.97, 58.2),
         ("machine", "mazak-vcn530", 0.42, 25.1), ...]

    scope is "area" or "machine"; ref is the area name or machine slug.
    Return None to skip this tick; raise to trigger the runner's backoff.
    """
    raise NotImplementedError


async def main() -> None:
    if not _SOURCE_IMPLEMENTED:
        log.info(
            "energy real collector: STRUCTURE ONLY — implement read_meters() and "
            "set _SOURCE_IMPLEMENTED = True to go live (see COLLECTORS.md)"
        )
        return

    async def tick() -> None:
        rows = await read_meters()
        for scope, ref, kwh, kw in rows or []:
            await write_energy(scope, ref, round(kwh, 4), round(kw, 2))

    await serve("energy", tick, interval_s=POLL_S)


if __name__ == "__main__":
    run(main())
