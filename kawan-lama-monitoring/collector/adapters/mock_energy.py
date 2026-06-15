"""
Mock energy writer (DATA_CONTRACT §Seam #3).
Writes plausible kW/kWh to efactory.energy_readings every 60 s so the
Energy page renders before real power-meter integration (Step 8).

Day-cycle model: baseline × sin-wave peaking at noon, ±12% jitter.
Replace with real Modbus-TCP or external-collector feed in Step 8.
"""
import asyncio
import logging
import math
import random
import time

from collector.db import write_energy

log = logging.getLogger(__name__)

_INTERVAL_S = 60

# Area baselines kW — "Showroom Bawah" carries the heavy machines
_AREA_KW: dict[str, float] = {
    "Office Area":    8.0,
    "Showroom Atas": 35.0,
    "Showroom Bawah": 58.0,
}

# Machine baselines kW (exhibition running)
_MACHINE_KW: dict[str, float] = {
    "mazak-integrex":  32.0,
    "mazak-vcn530":    25.0,
    "gut-feeler":      22.0,
    "fanuc-robot":     12.0,
    "mitutoyo-cmm":     4.5,
    "trubend":         45.0,
    "panasonic-weld":  18.0,
    "packaging":       14.0,
    "pudu-amr":         3.0,
}


def _day_factor() -> float:
    """0.55 at midnight, peaks ~1.0 around noon (8 h work window)."""
    hour = (time.time() % 86400) / 3600
    return 0.55 + 0.45 * max(0.0, math.sin(math.pi * (hour - 6) / 11))


async def poll_energy() -> None:
    while True:
        factor = _day_factor()
        try:
            for area, base in _AREA_KW.items():
                kw = base * factor * random.uniform(0.88, 1.12)
                kwh = kw * (_INTERVAL_S / 3600)
                await write_energy("area", area, round(kwh, 4), round(kw, 2))

            for slug, base in _MACHINE_KW.items():
                kw = base * factor * random.uniform(0.85, 1.15)
                kwh = kw * (_INTERVAL_S / 3600)
                await write_energy("machine", slug, round(kwh, 4), round(kw, 2))

            log.info(
                "mock_energy: wrote %d rows (factor=%.2f)",
                len(_AREA_KW) + len(_MACHINE_KW), factor,
            )
        except Exception as exc:
            log.warning("mock_energy write failed: %s", exc)

        await asyncio.sleep(_INTERVAL_S)
