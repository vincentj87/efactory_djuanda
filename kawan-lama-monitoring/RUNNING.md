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
$psql = "C:\Program Files\PostgreSQL\15\bin\psql.exe"
& $psql -U postgres -h localhost -d MitsubishiDB -f db/schema.sql
python db/seed.py
& $psql -U postgres -h localhost -d MitsubishiDB -f db/migrate_per_machine_tables.sql
& $psql -U postgres -h localhost -d MitsubishiDB -f db/migrate_logging_tables.sql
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
& "C:\Program Files\PostgreSQL\15\bin\psql.exe" -U postgres -h localhost -d MitsubishiDB -c "SELECT efactory.purge_old();"
```
