# Running the stack (Windows / PowerShell)

Three services: **data collector** (writes the DB), **API** (FastAPI :8000),
**frontend** (Vite :5173).

The collector runs as **one program per machine** — separate processes split
into live (`collector/real/`) and dummy (`collector/mock/`) sets — so if one
machine's feed crashes or is stopped, the others keep running. Start a whole set
with one script, or launch a single machine on its own. Full reference:
`collector/COLLECTORS.md`.

> A legacy single-process collector (`python -m collector.main`, dummy via
> `USE_MOCK=1`) still works but has **no per-machine isolation** — see §2b.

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
USE_MOCK=1        # only used by the legacy single-process collector (§2b)
```

While `CMM_MTCONNECT_URL` still contains the `CMM_AGENT_HOST` placeholder the
real CMM collector disables itself (one log line) and the CMM dummy feed covers
it instead. Point it at the real agent to go live (see §4).

## 2. Start

### 2a. Per-machine collectors (recommended)

```powershell
cd "C:\IOT\Djuanda Exhibition\Kawan Lama Machine Montoring Dashboard\kawan-lama-monitoring"

# Collectors — dummy data, one process per machine (opens a window each).
# Good sign per window: "<slug> collector: started (interval=...)"
.\run-mock-collectors.ps1

# ...or just one machine:
python -m collector.mock.mazak_vcn530

# API (Terminal of its own). Good sign: "Uvicorn running on http://0.0.0.0:8000"
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000

# Frontend → open http://localhost:5173 (vite.config.ts sets host:true,
# so the LAN URL works too)
cd frontend; npm run dev
```

Real collectors use the same pattern (`.\run-collectors.ps1`, or
`python -m collector.real.<machine>`). Only `collector.real.mitutoyo_cmm` is
implemented today; the rest are structure-only and exit with one
`STRUCTURE ONLY …` line until their `read_source()` is wired (see §4 and
`collector/COLLECTORS.md`).

To stop one machine, close its window (or Ctrl+C in it) — the others keep going.

### 2b. Legacy single-process collector (alternative)

```powershell
# All-in-one collector: CMM + energy, plus all 9 mocks when USE_MOCK=1.
# Good sign: "mock_writer: started for 9 machines"
python -m collector.main
```

No per-machine isolation — one failing task can take the whole process down.

## 3. Verify

```powershell
Invoke-RestMethod http://localhost:8000/api/machines | Format-Table slug, status, kw
Invoke-RestMethod "http://localhost:8000/api/machines/mazak-vcn530/logging?limit=2"   # native CNC format
Invoke-RestMethod "http://localhost:8000/api/machines/mitutoyo-cmm/logging?limit=2"   # native CMM format
```

Dashboard: floor plan shows 9 machines LIVE; `/machine/<slug>` pages show
moving values (slugs in `frontend/src/machines.config.ts`).

## 4. Stop / go real

- **Stop:** close each collector window (or Ctrl+C), then the API and frontend.
- **Per-machine, go real:** implement `read_source()` in the machine's
  `collector/real/<machine>.py` and set `_SOURCE_IMPLEMENTED = True`, then run
  that real collector and stop its matching `collector.mock.<machine>` (don't run
  both for one slug — they'd interleave fake and live rows).
- **Real CMM:** set `CMM_MTCONNECT_URL` to the agent, leave `CMM_ENABLED=1`, and
  run `python -m collector.real.mitutoyo_cmm`. The CMM dummy feed auto-disables.
- **Real CNCs:** the Mitsubishi logger writes the same `public.loggingtable_*`
  format directly — just stop the CNC's mock collector so it doesn't compete.

## Housekeeping

Raw samples grow ~43k rows/day/machine. Trim periodically (keeps 7 days,
never touches the real loggingtable_vmc1160 / vmx1020):

```powershell
& "C:\Program Files\PostgreSQL\15\bin\psql.exe" -U postgres -h localhost -d MitsubishiDB -c "SELECT efactory.purge_old();"
```
