# Building this with Claude Code — prompt sequence

Run `claude` inside an empty `kawan-lama-monitoring/` folder with this
`design_handoff_machine_monitoring/` package copied in. Feed the prompts **in order**,
reviewing each step before moving on. Always tell Claude to read the package docs first.

> Kickoff (paste first):
> "Read `design_handoff_machine_monitoring/README.md`, `ARCHITECTURE.md`, and
> `DATA_CONTRACT.md` in full before writing code. We're building a local, no-auth machine
> monitoring app: Vite+Vue3+TS frontend, FastAPI (REST+WebSocket), a small Python
> MTConnect collector, and existing Postgres. CNC data already arrives in Postgres from an
> external collector — we only READ it. Follow the data contract exactly. Don't invent new
> data shapes. Confirm the plan, then we'll go step by step."

### Step 1 — Scaffold
"Create the monorepo exactly as in `ARCHITECTURE.md` (frontend/, api/, collector/, db/,
.env.example, run.sh). Set up the Vite+Vue3+TS app with Vue Router + Pinia, and Python
venv requirement files. No business logic yet — just a runnable skeleton and the four empty
routes."

### Step 2 — Database
"Apply `db/schema.sql` to `$DATABASE_URL`. Write `db/seed.py` that upserts the machines
from `machines.seed.json` into `efactory.machines`. Verify with a query."

### Step 3 — API (read + live)
"Implement the FastAPI app per `DATA_CONTRACT.md` §2–§4: REST endpoints reading
`v_machine_latest` and the history/oee/energy tables, building `MachineSnapshot` objects.
Add the `/ws` WebSocket: on connect send `snapshot`; run `LISTEN telemetry` on a dedicated
asyncpg connection and broadcast `update` per NOTIFY. Use a Pydantic model matching
`MachineSnapshot`. Add CORS for the Vite origin."

### Step 4 — Collector (CMM via MTConnect)
"Implement `collector/main.py` + `adapters/mtconnect.py`: poll the CMM agent's `/current`
every `pollMs`, call `parse_mtconnect(xml)` → `(status, CmmMetrics)`, write `machine_status`
+ `telemetry` + `quality_measurements`. Leave the XML mapping in `parse_mtconnect` as a
clearly-marked TODO with a placeholder that reads `adapters/sample_mtconnect.xml` if
present (Seam #2). Also add `adapters/mock_energy.py` to populate `energy_readings` so the
Energy page renders (Seam #3). Make the collector run fine even if the CMM endpoint is
unreachable (log + keep going)."

### Step 5 — Mock so it runs today
"Add a `collector/adapters/mock_cnc.py` (dev-only, behind an env flag `USE_MOCK=1`) that
writes plausible `telemetry`/`machine_status`/`production` rows for the CNC/robot/press/
pack/amr machines using the exact field names in `DATA_CONTRACT.md` §4, so the whole app is
demoable before the real external collector is connected. The trigger will push these over
WebSocket automatically."

### Step 6 — Frontend port (the design)
"Port the design in `design_reference/` to Vue, pixel-faithfully:
- `ef-styles.css` → `src/styles/tokens.css` + `base.css` (keep all tokens/values).
- Build `AppSidebar.vue` from `ef-sidebar.js` (nav + expandable Machine Detail submenu +
  collapse + auto-minimize, persisted via the `sidebar` Pinia store).
- `Dashboard.vue` = `FloorPlan.vue` (SVG + absolutely-positioned `MachineNode.vue` cards
  with beacon + router-link) + OEE rail (`OeeDonut`, `ApqBars`, `TrendChart`).
- `MachineList.vue`, `Energy.vue` from their HTML.
- `MachineDetail.vue` adaptive by `kind` using `detail/*` subcomponents — port the exact
  per-kind fields/markup from `ef-machine-detail.js`.
- Implement `lib/stageFit.ts` (scale 1920×1080, guard 0-size viewport),
  `lib/ws.ts` (auto-reconnect), and the `live` Pinia store.
Wire every readout to `useLiveStore`. Do NOT keep the simulated engines — the WebSocket is
the data source. Match fonts (Raleway + JetBrains Mono) and the `bg-elegant.png` background."

### Step 7 — OEE job
"Implement `api/oee_job.py`: every 60s compute A/P/Q/OEE per machine from run time,
ideal cycle (machines.config), and CMM good/total; upsert into `oee_intervals`. Expose via
`/api/oee/{slug}`."

### Step 8 — Wire real data (when available)
"(a) Seam #1: once the external CNC table schema is known, either point that collector at
the canonical tables or create mapping VIEWS + an AFTER INSERT NOTIFY trigger (template in
`db/schema.sql`). (b) Seam #2: implement `parse_mtconnect` from a real sample XML.
(c) Seam #3: replace `mock_energy` with the real energy source."

### Step 9 — Run & verify
"Wire `run.sh`, start everything, open http://localhost:5173. Verify: all 9 machines show
live status, clicking a machine routes to its detail, OEE/energy render, WebSocket
reconnects after an API restart. Add a daily `purge_old()` cron note."

---

## Tips
- Keep Claude honest about the **data contract** — if it proposes a different field name,
  point it back to `DATA_CONTRACT.md §4`.
- Build with **mock data (Step 5) first** so the UI is verifiable before any machine is wired.
- Do steps **one at a time**; commit between steps.
- The three unknowns (external CNC schema, MTConnect XML, energy source) are isolated to
  Step 8 — everything else can be finished and demoed without them.
