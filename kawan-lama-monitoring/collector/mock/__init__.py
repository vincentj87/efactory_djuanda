"""
Mock (dummy-data) collectors — one program per machine.

Each module here is launched as its own process, e.g.::

    python -m collector.mock.mazak_vcn530
    python -m collector.mock.energy

so stopping or crashing one machine's dummy feed leaves the rest running. The
per-machine modules are tiny: they hand their slug to ``engine.main()``, which
reuses the existing per-kind builders from collector/adapters/mock_writer.py to
generate one machine's telemetry. This is the dummy counterpart to the live
collectors in collector/real/.
"""
