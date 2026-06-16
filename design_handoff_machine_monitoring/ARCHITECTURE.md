# Architecture & Run

Bare-process deployment on the host laptop (no Docker). Three processes + Postgres.

## Repo layout
```
kawan-lama-monitoring/
├─ frontend/                 # Vite + Vue 3 + TS
│  ├─ index.html
│  ├─ vite.config.ts
│  └─ src/
│     ├─ main.ts  router.ts
│     ├─ pages/        Dashboard.vue  MachineList.vue  Energy.vue  MachineDetail.vue
│     ├─ components/   AppSidebar.vue  FloorPlan.vue  MachineNode.vue
│     │                OeeDonut.vue  ApqBars.vue  TrendChart.vue  BarChart.vue
│     │                Dro.vue  SpindleBox.vue  StatTile.vue  StatusTimeline.vue
│     │                detail/  CncDetail.vue CmmDetail.vue RobotDetail.vue
│     │                         PressDetail.vue PackDetail.vue AmrDetail.vue
│     ├─ stores/       live.ts  sidebar.ts          # Pinia
│     ├─ lib/          ws.ts  api.ts  format.ts  stageFit.ts
│     ├─ styles/       tokens.css  base.css         # ported from ef-styles.css
│     ├─ machines.config.ts                          # from machines.seed.json
│     └─ assets/       (the 3 PNGs)
├─ api/                      # FastAPI
│  ├─ main.py  ws.py  db.py
│  ├─ routes/  machines.py  oee.py  energy.py
│  ├─ oee_job.py                                      # ~1/min OEE compute
│  └─ requirements.txt        # fastapi uvicorn[standard] asyncpg pydantic
├─ collector/                # Python asyncio (CMM/MTConnect only)
│  ├─ main.py
│  ├─ adapters/  mtconnect.py  mock_energy.py  sample_mtconnect.xml
│  ├─ db.py
│  └─ requirements.txt        # httpx asyncpg lxml
├─ db/   schema.sql  seed.py
├─ .env.example
└─ run.sh
```

## Ports
- Frontend (Vite preview): **5173**
- API (Uvicorn): **8000** — REST under `/api`, WebSocket at `/ws`
- Postgres: existing (e.g. **5432**)

## Environment (`.env`)
```
DATABASE_URL=postgresql://user:pass@localhost:5432/yourdb
API_HOST=0.0.0.0
API_PORT=8000
VITE_API_BASE=http://localhost:8000        # frontend reads this
CMM_MTCONNECT_URL=http://CMM_AGENT_HOST:5000
```

## `run.sh` (bare processes)
```bash
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export $(grep -v '^#' .env | xargs)

# one-time: python -m venv .venv && source .venv/bin/activate
#           pip install -r api/requirements.txt -r collector/requirements.txt
#           psql "$DATABASE_URL" -f db/schema.sql && python db/seed.py
source .venv/bin/activate

# API
uvicorn api.main:app --host "$API_HOST" --port "$API_PORT" &  API=$!
# Collector (one process, one DB pool; dummy/real per machine via COLLECTOR_* in .env)
python -m collector &                                         COL=$!
# Frontend (build once, then preview; or use `npm run dev` in dev)
( cd frontend && npm run build && npm run preview -- --host --port 5173 ) & FE=$!

trap "kill $API $COL $FE 2>/dev/null || true" EXIT
wait
```

Retention: add a cron entry (or a `while sleep 3600` loop) running
`psql "$DATABASE_URL" -c "SELECT efactory.purge_old();"` daily.

## Why this shape
- **No broker:** Postgres `LISTEN/NOTIFY` (trigger in `schema.sql`) pushes changes to the
  API, which fans out over WebSocket. Works for *both* the external CNC writer and our
  collector because the trigger is on the table, not the writer.
- **Collector is tiny:** CNC is already in Postgres; we only poll the Mitutoyo CMM.
- **Kiosk-friendly:** no auth; the wall screen just opens `http://localhost:5173`.

## Exhibition display
Open the frontend in a fullscreen browser (kiosk mode) on the wall screen. The stage
auto-scales 1920×1080 to the panel. Keep one browser per screen; routes are deep-linkable
(`/machine/gut-feeler`, etc.) if you want a second screen pinned to one machine.
