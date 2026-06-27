# Running the stack (Windows / PowerShell)

Three services: **data collector** (writes the DB), **API** (FastAPI :8000),
**frontend** (Vite :5173).

The collector runs as **one process with one database pool** — every machine
runs inside it, each using **dummy** or **real** data per your `.env`. If one
machine's read fails it's retried in isolation without stopping the others. Full
reference: `collector/README.md`.

## 0. One-time setup (fresh machine only)

```powershell
cd "C:\IOT\Djuanda Exhibition\Kawan Lama Machine Montoring Dashboard\kawan-lama-monitoring"

pip install -r api/requirements.txt -r collector/requirements.txt
cd frontend; npm install; cd ..

$env:PGPASSWORD='Efactory@2026'
$psql = "C:\Program Files\PostgreSQL\16\bin\psql.exe"
& $psql -U postgres -h localhost -d mitsubishidb -f db/schema.sql
python db/seed.py
& $psql -U postgres -h localhost -d mitsubishidb -f db/migrate_per_machine_tables.sql
& $psql -U postgres -h localhost -d mitsubishidb -f db/migrate_logging_tables.sql
```

## 1. .env

```
DATABASE_URL=postgresql://postgres:Efactory%402026@localhost:5432/MitsubishiDB
API_HOST=0.0.0.0
API_PORT=8000
VITE_API_BASE=http://localhost:8000
CMM_MTCONNECT_URL=http://CMM_AGENT_HOST:5000
CMM_POLL_MS=1000
CMM_ENABLED=1
COLLECTOR_MODE=mock          # default data for every machine: mock | real
COLLECTOR_REAL=mitutoyo-cmm  # machines (by slug) to run REAL instead of mock
```

`COLLECTOR_MODE` is the default for every machine; `COLLECTOR_REAL` /
`COLLECTOR_MOCK` / `COLLECTOR_OFF` are per-machine slug lists that override it.
While `CMM_MTCONNECT_URL` still contains the `CMM_AGENT_HOST` placeholder the
real CMM source does nothing (one log line) — use mock mode for it instead.
Full guide: `collector/README.md`.

## 2. Start

### 2a. Collector (one process, one DB pool)

```powershell
cd "C:\IOT\Djuanda Exhibition\Kawan Lama Machine Montoring Dashboard\kawan-lama-monitoring"

# Start the collector. Dummy/real per machine comes from .env (COLLECTOR_*).
# Good sign: "collector gate: one process / one DB pool - 1 real, 9 mock, ..."
.\run-collectors.ps1

# Preview exactly what will run, without starting it:
.\run-collectors.ps1 -List

# ...or run just one machine while debugging:
python -m collector --only mazak-vcn530

# API (its own terminal). Good sign: "Uvicorn running on http://0.0.0.0:8000"
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000

# Frontend → open http://localhost:5173 (vite.config.ts sets host:true,
# so the LAN URL works too)
cd frontend; npm run dev
```

To stop the collector, Ctrl+C its window — all machines stop together.

### 2b. Real VMX1020 OEE (its own job)

The real VMX1020 CNC's OEE is computed from the native logger tables
(`loggingtable_vmx1020` for A/P, `loggingtable_mitutoyo_cmm` for Q) and written
to `public.oee_vmx1020`. It is **also bridged onto the floor-map OEE panel**: the
job mirrors A/P/Q into `efactory.oee_intervals` for the `gut-feeler` (GUT Feeler
GV-403) node, and the mock skips OEE for that slug, so the focus-machine donut +
trend show the *real* VMX1020 numbers (slug via `KL_OEE_BRIDGE_SLUG`, blank to
disable). **The collector must be (re)started after this change so it stops
writing mock OEE for gut-feeler.** Run the job in its own terminal:

```powershell
python -m collector.oee_vmx1020              # loop ~60s
python -m collector.oee_vmx1020 --once       # compute one row and exit
python -m collector.oee_vmx1020 --once --date 2026-06-19   # validate vs past CMM data
```

Formula (1:1 with the plant reference calc):
- **A** = `run_time` / `elapsed_time`, where `elapsed_time` = now − today's shift
  start (08:00 local, `KL_SHIFT_START="HH:MM"`). Clamped to ≤ 100%. `run_time` =
  `VMX1020_CYCLE_1`. (NOT the POWER_ON counter — A is run vs wall-clock.)
- **P** = (`part_count` · `ideal_cycle`) / `run_time`, **capped at 100%**.
  `part_count` = `VMX1020_PART_COUNT_1` (plant logger; falls back to CMM
  inspected count if the column is missing); `ideal_cycle` = 50 min default
  (`KL_IDEAL_CYCLE_S`, seconds).
- **Q** = `ok` / (`ok`+`ng`) from today's CMM inspections; **0 when ok = 0**.
- **OEE** = A · P · Q.

First run creates the table; `db/migrate_oee_vmx1020.sql` does the same explicitly.

### 2c. Real NC run-status (its own job)

The real Mitsubishi CNCs report an **operation-status code 0–7** in their native
logger tables (`loggingtable_vmx1020` / `loggingtable_vmc1160`, column
`<PREFIX>_NC_RUN_STATUS_1`). This job maps that code to the dashboard's
run/standby/off colour **and** records the exact NC state text, bridging both
onto two nodes: **Feeler VMX1020** (`gut-feeler`, from `loggingtable_vmx1020`) and
**GUT VMC1160** (`gut-vmc1160`, from `loggingtable_vmc1160`).

Mapping: `0 RST`→sb, `1 EMG`→off, `2 RDY`→sb, `3 AUT`→run, `4 SYN`→run,
`5 CRS`→run, `6 BST`→sb, `7 HLD`→sb. The mock skips writing status for these two
slugs (`KL_STATUS_BRIDGE_SLUGS`), so **restart the collector** after enabling this
so it stops faking their status. Run the job in its own terminal:

```powershell
python -m collector.status_nc          # loop ~5s
python -m collector.status_nc --once   # bridge one cycle and exit
```

First run self-creates `efactory.machine_nc_status`; `db/migrate_nc_status.sql`
does the same explicitly. The detail page shows the NC text (e.g.
"AUT — In automatic operation") next to the status badge.

## 3. Verify

```powershell
Invoke-RestMethod http://localhost:8000/api/machines | Format-Table slug, status, kw
Invoke-RestMethod "http://localhost:8000/api/machines/mazak-vcn530/logging?limit=2"   # native CNC format
Invoke-RestMethod "http://localhost:8000/api/machines/mitutoyo-cmm/logging?limit=2"   # native CMM format
```

Dashboard: floor plan shows 9 machines LIVE; `/machine/<slug>` pages show
moving values (slugs in `frontend/src/machines.config.ts`).

## 4. Stop / go real

- **Stop:** Ctrl+C the collector window, then the API and frontend.
- **Go real for a machine:** implement its `read()` in `collector/real.py` and set
  `implemented = True`, then add its slug to `COLLECTOR_REAL` in `.env` (or pass
  `--real <slug>`). No second process needed — the one gate switches that machine
  from dummy to live.
- **Real CMM:** set `CMM_MTCONNECT_URL` to the agent, leave `CMM_ENABLED=1`, and
  put `mitutoyo-cmm` in `COLLECTOR_REAL` (already there in the sample `.env`).
- **Real CNCs:** the Mitsubishi logger writes the same `public.loggingtable_*`
  format directly — set those machines to `real` once `read()` is wired so the
  dummy feed stops competing.

## Housekeeping

Raw samples grow ~43k rows/day/machine. Trim periodically (keeps 7 days,
never touches the real loggingtable_vmc1160 / vmx1020):

```powershell
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -h localhost -d mitsubishidb -c "SELECT efactory.purge_old();"
```
