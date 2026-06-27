# Handoff: Kawan Lama — Smart e-Factory Machine Monitoring

## Overview
A real-time machine-floor monitoring dashboard for the Kawan Lama Solution showroom
(Expo Juanda 2026). It shows OEE for CNC machines, live equipment telemetry (spindle,
axes, status), CMM quality feedback, and energy consumption — across four screens.

This package turns the approved **HTML design prototype** into a production app on the
target stack:

| Layer            | Choice                                                |
|------------------|-------------------------------------------------------|
| Frontend         | **Vite + Vue 3** (`<script setup>`, TypeScript)       |
| Router / state   | Vue Router + Pinia                                     |
| API              | **Python FastAPI** (REST + WebSocket)                 |
| Collector        | **Python asyncio** — *Mitutoyo CMM via MTConnect only*|
| Database         | **Existing Postgres** (plain; raw telemetry kept 7d)  |
| Live transport   | WebSocket push, backed by Postgres `LISTEN/NOTIFY`    |
| Auth             | None (open LAN kiosk)                                  |
| Deployment       | Bare processes via `run.sh` (no Docker)               |

> **CNC data is already in Postgres.** An external data collector publishes all CNC
> telemetry directly to the database. This app **reads** that data — it does **not**
> collect it. The only collector we build is for the Mitutoyo CMM (MTConnect).

---

## About the design files
Everything in `design_reference/` is a **design prototype built in HTML/CSS/JS** —
it demonstrates the intended look, layout, and live behavior. It is **not** production
code to ship as-is. The task is to **recreate these screens in a Vite + Vue 3 app**,
reusing the exact visual tokens and component structure, and replace the *simulated*
data engine with real data from the API.

The simulated engine (`ef-engine.js`, `ef-machine-detail.js`) is intentionally written
so its data objects mirror the **real API contract** (see `DATA_CONTRACT.md`) — port the
shapes directly.

## Fidelity
**High-fidelity.** Final colors, typography, spacing, and interactions. Recreate
pixel-faithfully. All design tokens are listed below and in `design_reference/ef-styles.css`.

---

## Screens / Views

The app is a fixed **1920×1080** stage that scales to fit any viewport (letterbox on
black). A persistent left **sidebar** is shared by all screens.

### 1. Dashboard  (`/`)
- **Purpose:** at-a-glance floor overview for the showroom wall screen.
- **Layout:** two-column grid `1.5fr / 1fr`, gap 18px, padding 18×22.
  - **Left — Showroom Layout (machine zone):** a schematic floor plan (SVG walls/aisles)
    with 9 **machine cards** absolutely positioned. Each card is a **clickable link** to
    its detail page and carries a pulsing **status beacon** on top (green=running,
    amber=standby, red=off). Header chip shows "N of 9 running".
  - **Right — OEE rail (GUT Feeler GV-403):** OEE donut + Availability/Performance/Quality
    bars, an OEE trend area chart, and Mitutoyo CMM quality feedback (OK/NG/rate).

### 2. Machine List  (`/machines`)
- **Purpose:** full tabular status of all 9 machines.
- **Layout:** single panel. Top row of 4 summary cards (Running / Standby / Off / Avg
  Utilization). Then a fixed-layout table: No · Machine (+type) · Status badge · Axis/Robot
  · Run Hour · Utilization bar · Parts Today · Power (kW) · Updated.

### 3. Energy Consumption  (`/energy`)
- **Purpose:** energy KPIs and breakdown.
- **Layout:** top row of 4 KPI cards (Total Today / Total Month / Peak Demand / CO₂
  Reduction) with delta sublines; then a panel with an hourly **total-consumption area
  chart** and three **by-area** mini bar charts (Office, Showroom Atas, Showroom Bawah).

### 4. Machine Detail  (`/machine/:slug`)
- **Purpose:** deep view of one machine; **adaptive by machine kind**.
- **Layout:** hero bar (icon, name, type, zone, status badge, 4 stat tiles) +
  `1.5fr / 1fr` body (primary panel + secondary panel). Header has a **Back to Floor**
  button. Every primary panel ends with an **Availability — Today** timeline.
- **Six kind variants** (see `design_reference/ef-machine-detail.js` for exact fields):
  - **cnc** (Mazak Integrex, Mazak VCN-530C, GUT Feeler): XYZ(BC) DRO, spindle RPM + load
    bar, program/part/tool/feed, + **OEE** secondary panel.
  - **cmm** (Mitutoyo Crysta-Apex S): PASS/FAIL result, per-feature deviation table,
    pass-rate summary.
  - **robot** (FANUC cell): mode/program/cycle/payload/reach, J1–J6
    joint grid, throughput summary. (The MV1200S wire-EDM is a robot-kind node
    too, but renders the dedicated EDM panel: job/material/program + X/Y/Z/U/V axes.)
  - **press** (TruBend 5170): tonnage bar, program/part/angle/bends, output summary.
  - **pack** (Packaging): throughput bar, seal temp/jam rate, progress donut.
  - **amr** (PUDU AMR T300): mission/speed/payload/distance, battery bar, activity summary.

### Sidebar (shared)
Rendered by one module (`ef-sidebar.js` → port to `<AppSidebar>`):
- Nav: Dashboard, Machine List, Energy Consumption, **Machine Detail** (expandable
  submenu listing all 9 machines with status dots — links to `/machine/:slug`), plus
  soft items Alarm/Report/Settings.
- **Collapse** button → icon-only rail (logo swaps to the red KL mark).
- **Auto-minimize** toggle → rail that expands to full width on hover (overlay, no reflow).
- State persists in `localStorage` (`kl_sidebar_v1`). Active route + active machine are
  highlighted automatically.

---

## Interactions & behavior
- **Machine card / submenu click →** navigate to `/machine/:slug`.
- **Status beacon:** CSS pulse; amber paused, red faster.
- **Live values:** all numeric readouts update from the WebSocket (no page reload). Donuts/
  bars animate via CSS transitions (`width` / `stroke-dashoffset`, .6–.7s ease).
- **Stage scaling:** `transform: scale(min(vw/1920, vh/1080))`, recomputed on resize/load;
  must guard against a transient 0-size viewport (retry via `requestAnimationFrame`).
- **Reduced motion:** disable pulse/scroll animations under `prefers-reduced-motion`.
- **Reconnect:** WebSocket client should auto-reconnect with backoff and re-request a
  snapshot on reconnect.

## State management (Pinia)
- `useLiveStore`: `machines: Record<slug, MachineSnapshot>`, `connected: boolean`,
  `lastUpdate`. Actions: `connect()`, `applySnapshot()`, `applyUpdate(slug, patch)`.
- `useSidebarStore`: `collapsed`, `auto`, persisted to localStorage.
- Pages are thin; components read from `useLiveStore`.

---

## Design tokens (from `ef-styles.css`)

**Colors**
| Token | Hex |
|---|---|
| Brand red | `#E2231A` (deep `#B81C14`) |
| Page bg | `#0A0B0D` |
| Panel | `rgba(17,19,25,.92)` |
| Inset | `#0D0F13` |
| Border | `#23262E` (soft `#1B1E25`) |
| Text | `#E9EBEF` / sub `#AEB4BE` / muted `#727883` |
| Green (run) | `#34C36B` | 
| Amber (standby) | `#E3A312` |
| Off/red | `#E2231A` |
| Steel (perf) | `#5B8DEF` |

**Type**
- Sans: **Raleway** (300–700) — UI text/headings
- Mono: **JetBrains Mono** (400–600) — all numeric readouts (`tabular-nums`)
- Headings 600 weight; OEE value 500 weight, big; labels uppercase, letter-spacing .05–.16em.

**Radii / shadow:** cards 16px, tiles/insets 10–13px; panel shadow
`0 18px 40px -28px rgba(0,0,0,.9)`.

**Background:** `assets/bg-elegant.png` (subtle steel glow top-left, red glow bottom-right,
faint technical rings) under translucent panels.

---

## Assets
In `design_reference/assets/`:
- `kawan-lama-logo-light-cropped.png` — full logo (dark-mode, white wordmark + red mark).
- `kl-mark2.png` — square red mark only (for the collapsed rail).
- `bg-elegant.png` — page background.

Machine card icons and all UI glyphs are **inline SVG** in the JS files — copy them into
Vue components.

---

## Files in this package
- `README.md` — this file (start here).
- `ARCHITECTURE.md` — services, repo layout, `run.sh`, ports, env.
- `DATA_CONTRACT.md` — canonical DB → API → WS → UI data shapes + the 3 integration seams.
- `db/schema.sql` — Postgres schema, NOTIFY trigger, retention.
- `machines.seed.json` — the 9 machines (slug/name/type/kind/zone) for seeding + UI config.
- `CLAUDE_CODE_PROMPTS.md` — copy-paste prompt sequence to build this with Claude Code.
- `design_reference/` — the HTML/CSS/JS prototype + assets (visual + data-shape reference).

## Build order (summary — full prompts in `CLAUDE_CODE_PROMPTS.md`)
1. Scaffold monorepo (`frontend/`, `api/`, `collector/`, `db/`, `run.sh`).
2. Apply `db/schema.sql`; seed `machines` from `machines.seed.json`.
3. FastAPI: REST reads + WebSocket fed by Postgres `LISTEN telemetry`.
4. Collector: MTConnect poller for the CMM (parser stubbed until sample XML).
5. Frontend: port the 4 screens + sidebar to Vue, wire `useLiveStore` to the WebSocket.
6. Map the **external CNC tables** into the canonical views (seam #1); fill the
   **MTConnect parser** (seam #2) and **energy source** (seam #3) when data is available.
