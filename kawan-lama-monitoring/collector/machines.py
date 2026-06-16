"""
The list of machines, loaded from the shared seed file.

One Machine = one thing the gate collects from. Every machine in
design_handoff_machine_monitoring/machines.seed.json becomes a Machine, plus one
extra pseudo-machine, ``energy``, for the power-meter readings (which aren't tied
to a single machine).

This is the single source of truth for "what do we collect?" — the gate, the
mode config, and both data sources all work off this list.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

# collector/machines.py -> kawan-lama-monitoring -> "...Dashboard" -> seed file
_SEED = (
    Path(__file__).resolve().parent.parent.parent
    / "design_handoff_machine_monitoring"
    / "machines.seed.json"
)

# The energy task isn't one machine — it writes area + per-machine kW/kWh. We
# model it as a machine so the gate can run/select it with the same mode rules.
ENERGY_SLUG = "energy"


@dataclass
class Machine:
    slug: str            # URL/DB key, e.g. "mazak-vcn530"
    name: str            # human label
    kind: str            # cnc | cmm | robot | press | pack | amr | energy
    config: dict = field(default_factory=dict)
    id: int | None = None  # efactory.machines.id, filled in by the gate at startup


def load_machines() -> list[Machine]:
    """Every machine from the seed, plus the synthetic ``energy`` machine."""
    data = json.loads(_SEED.read_text(encoding="utf-8"))
    machines = [
        Machine(slug=m["slug"], name=m["name"], kind=m["kind"], config=m.get("config", {}))
        for m in data["machines"]
    ]
    machines.append(Machine(slug=ENERGY_SLUG, name="Energy meters", kind="energy"))
    return machines
