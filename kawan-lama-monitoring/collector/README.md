# Collector

Reads each machine and writes it to the database. The dashboard reads the
database. That's it.

It runs as **one process** with **one database connection pool** — the single
"gate" to Postgres. Every machine runs inside that one process, and each one can
independently use **dummy** data or **real** data.

```
python -m collector
```

## Choosing dummy vs real

You set one default, then list the exceptions by machine **slug**. Put this in
`.env` (project root):

```
COLLECTOR_MODE=mock                 # default for every machine: mock | real
COLLECTOR_REAL=mitutoyo-cmm         # these machines use REAL data instead
COLLECTOR_MOCK=                     # force these back to dummy
COLLECTOR_OFF=                      # don't collect these at all
```

So the three common setups are:

| You want… | Settings |
|---|---|
| Everything dummy (demo) | `COLLECTOR_MODE=mock` |
| Everything real | `COLLECTOR_MODE=real` |
| Mostly dummy, a few real | `COLLECTOR_MODE=mock` + `COLLECTOR_REAL=gut-feeler,mitutoyo-cmm` |

You can also do it from the command line without editing `.env`:

```
python -m collector --list                          # show the plan, change nothing
python -m collector --mode real                     # everything real
python -m collector --real gut-feeler,mitutoyo-cmm  # these real, rest stay default
python -m collector --only mazak-vcn530             # run just one machine (debugging)
```

Always run `--list` first if you're unsure — it prints exactly what will run:

```
plan (slug -> mode):
  mazak-integrex  mock
  mazak-vcn530    mock
  gut-feeler      mock
  ...
  mitutoyo-cmm    real
  energy          mock
```

The machine slugs come from `design_handoff_machine_monitoring/machines.seed.json`.

## The files (there are only a few)

```
collector/
  __main__.py   what runs when you type `python -m collector` (handles the flags)
  gate.py       starts one task per machine; they share one DB pool
  config.py     turns COLLECTOR_* settings into "this machine = real/mock/off"
  machines.py   loads the machine list from the seed file
  writers.py    a "Sample" (one reading) + the ONE function that saves it to the DB
  mock.py       makes up realistic dummy readings (one builder per machine kind)
  real.py       reads real machines (only the CMM is done; the rest are stubs)
  mtconnect.py  parses the CMM's MTConnect XML
  db.py         the connection pool + the write_* functions (the gate to Postgres)
  runner.py     the loop that retries safely if a machine errors
```

The mental model: **a source (`mock.py` or `real.py`) produces a `Sample`, and
`writers.persist()` saves it.** Dummy and real go through the exact same save
path, so they always land in the database the same way.

## Making a real machine live

Only the Mitutoyo CMM has a real data source today. Every other machine in
`real.py` is a **stub** that the gate skips with a log line like:

```
mazak-vcn530 real: structure only — not started (implement it in collector/real.py)
```

To bring one live, open `collector/real.py` and:

1. Fill in `read()` for that machine's kind so it returns a `Sample` (the
   docstring at the top of `real.py` lists every field; copy the matching block
   from `mock.py` so the shape is right).
2. Set `implemented = True` for it.

Nothing else changes — the database wiring already works for both dummy and real.

### Real CMM
Set `CMM_MTCONNECT_URL` to the agent (e.g. `http://DESKTOP-XXXX:5000`), keep
`CMM_ENABLED=1`, and put the CMM in real mode (`COLLECTOR_REAL=mitutoyo-cmm`).
If the URL isn't set the CMM real source logs one line and does nothing — use
mock mode for demos.

## Why one process?

The collector used to launch one OS process per machine, and each opened its own
pool of ~10 connections. With ~10 machines that's ~100 connections and Postgres
falls over: `FATAL: sorry, too many clients already`. One process + one small
pool fixes that. A crash in one machine's `read()` is caught and retried by
`runner.serve()`, so it doesn't take the others down — only this process exiting
stops everything.
