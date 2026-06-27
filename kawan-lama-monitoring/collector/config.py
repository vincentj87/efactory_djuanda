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

# The demo floor-map slug whose OEE panel shows the *real* VMX1020 compute
# (collector/oee_vmx1020.py) instead of mock OEE. That job upserts its A/P/Q
# into efactory.oee_intervals for this slug; the mock skips OEE for it so the
# real numbers aren't overwritten each tick. Set blank to disable the bridge.
OEE_BRIDGE_SLUG = os.getenv("KL_OEE_BRIDGE_SLUG", "feeler-vmx-1020").strip()


def _slugs(value: str | None) -> set[str]:
    """Parse a comma/semicolon list of slugs into a set (blanks ignored)."""
    return {s.strip() for s in (value or "").replace(";", ",").split(",") if s.strip()}


# Dashboard nodes whose live status is bridged from the real Mitsubishi logger's
# NC run-status by collector/status_nc.py (NOT a real collector source). The mock
# skips writing machine_status for these slugs (see writers.persist) so it doesn't
# fight the bridge, like it skips OEE for OEE_BRIDGE_SLUG. Override via
# KL_STATUS_BRIDGE_SLUGS (comma list); blank disables the skip entirely.
#
# feeler-vmx-1020 is NOT here: it's a full real source (collector/real.RealVmx1020),
# so it writes its own real status/metrics through persist. Only gut-vmc1160
# (no real source yet) is bridged by status_nc.
STATUS_BRIDGE_SLUGS = _slugs(
    os.getenv("KL_STATUS_BRIDGE_SLUGS", "gut-vmc1160")
)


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
