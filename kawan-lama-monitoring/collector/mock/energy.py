"""Dummy energy collector (area + per-machine kW/kWh) — its own process.

Run: python -m collector.mock.energy

Reuses the existing day-cycle model in collector/adapters/mock_energy.py; that
poller already isolates its own errors, so a meter-write hiccup never stops it.
"""
from collector.adapters.mock_energy import poll_energy
from collector.runner import run

if __name__ == "__main__":
    run(poll_energy())
