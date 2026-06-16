"""
Pick real | mock | off for every machine — this is how you choose your data.

Everything starts at one default (COLLECTOR_MODE, "mock" if unset). Then you list
exceptions by slug. So "all dummy except the CMM is live" is just:

    COLLECTOR_MODE=mock
    COLLECTOR_REAL=mitutoyo-cmm

Precedence (later wins): default → COLLECTOR_MOCK → COLLECTOR_REAL → COLLECTOR_OFF.
CLI flags (--mode/--real/--mock/--only) merge on top of the .env values.
"""
from __future__ import annotations

import os

DEFAULT_MODE = "mock"


def _slugs(value: str | None) -> set[str]:
    """Parse a comma/semicolon list of slugs into a set (blanks ignored)."""
    return {s.strip() for s in (value or "").replace(";", ",").split(",") if s.strip()}


def resolve_modes(
    slugs: list[str],
    *,
    cli_mode: str | None = None,
    cli_real: str | None = None,
    cli_mock: str | None = None,
    cli_only: str | None = None,
) -> dict[str, str]:
    """Return {slug: "real"|"mock"|"off"} for every machine."""
    default = (cli_mode or os.getenv("COLLECTOR_MODE") or DEFAULT_MODE).lower()
    if default not in ("mock", "real"):
        default = DEFAULT_MODE

    real = _slugs(os.getenv("COLLECTOR_REAL")) | _slugs(cli_real)
    mock = _slugs(os.getenv("COLLECTOR_MOCK")) | _slugs(cli_mock)
    off = _slugs(os.getenv("COLLECTOR_OFF"))
    only = _slugs(cli_only)

    modes: dict[str, str] = {}
    for slug in slugs:
        if only and slug not in only:
            modes[slug] = "off"
            continue
        mode = default
        if slug in mock:
            mode = "mock"
        if slug in real:
            mode = "real"
        if slug in off:
            mode = "off"
        modes[slug] = mode
    return modes
