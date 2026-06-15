# Collectors — one program per machine

The collector is split so that **each machine runs as its own program (its own OS
process)**. If one machine's collector crashes, hangs, or is stopped, every other
machine keeps writing to the DB. There are two parallel sets:

- **`collector/real/`** — live-data collectors (one per machine + `energy`).
- **`collector/mock/`** — dummy-data collectors (one per machine + `energy`).

Each is launched independently, e.g.:

```powershell
python -m collector.mock.mazak_vcn530     # dummy data for one machine
python -m collector.real.mitutoyo_cmm     # live data for one machine
```

Or start them all at once (each in its own process), with the helper scripts in
the project root:

```powershell
.\run-mock-collectors.ps1     # all dummy collectors
.\run-collectors.ps1          # all real collectors
```

## Layout

```
collector/
  runner.py            shared run loop (serve) + __main__ entrypoint (run).
                       Isolates errors per machine and backs off on failure.
  db.py                shared DB writers (unchanged).

  real/                LIVE data — one module per machine
    _base.py           run_machine(): resolve machine, then read_source -> write
    mitutoyo_cmm.py    ✅ IMPLEMENTED (MTConnect) — the worked example
    mazak_integrex.py  ⛏ structure only
    mazak_vcn530.py    ⛏ structure only
    gut_feeler.py      ⛏ structure only
    fanuc_robot.py     ⛏ structure only
    trubend.py         ⛏ structure only
    panasonic_weld.py  ⛏ structure only
    packaging.py       ⛏ structure only
    pudu_amr.py        ⛏ structure only
    energy.py          ⛏ structure only (area + per-machine kW/kWh)

  mock/                DUMMY data — one module per machine
    engine.py          drives one machine, reusing the builders in
                       adapters/mock_writer.py
    <machine>.py       2-line wrappers: main("<slug>")
    energy.py          reuses adapters/mock_energy.py

  adapters/            existing building blocks (mtconnect parser, mock builders)
  main.py              LEGACY combined runner (still works; see below)
```

## Implementing a real collector (structure only → live)

Every `collector/real/<machine>.py` (except the CMM) is **structure only**: the
run loop, error isolation and DB writes are already wired — only the machine's
real data feed is missing, because it hasn't been provided yet. To bring one
live:

1. Implement `read_source()` to return one parsed sample (the docstring in each
   file gives the exact dict shape for that machine kind).
2. Set `_SOURCE_IMPLEMENTED = True` in that module.

Until then the program logs one `STRUCTURE ONLY …` line and exits cleanly, so
running `run-collectors.ps1` before the sources exist never spams errors.

Use **`collector/real/mitutoyo_cmm.py`** as the reference — it's the one machine
whose real source (MTConnect) already exists, and it follows the same
read → write → `serve()` shape.

## Real vs. dummy at the same time

- The CMM mock (`collector.mock.mitutoyo_cmm`) auto-disables when a real
  MTConnect agent is configured (`CMM_MTCONNECT_URL` set + `CMM_ENABLED=1`), so
  the live CMM collector owns its rows. Same rule as before.
- For any other machine, run the **real** collector once its source is live and
  stop the matching **mock** one (don't run both for the same slug — they'd
  interleave fake and live rows).

## Legacy combined runner

`python -m collector.main` still runs the old single-process collector (CMM +
energy, plus all 9 mocks when `USE_MOCK=1`). It's kept for backward
compatibility, but it has **no per-machine isolation** — one failing task can
take the whole process down. Prefer the per-machine programs above.
```
