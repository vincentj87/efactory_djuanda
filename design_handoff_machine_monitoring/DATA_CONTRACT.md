# Data Contract — DB → API → WebSocket → UI

This is the single source of truth for data shapes. The simulated objects in
`design_reference/ef-machine-detail.js` (the `M` map) and `ef-engine.js` already match
these shapes — port them directly.

---

## 1. Canonical Postgres tables
Defined in `db/schema.sql`. The **external CNC collector** should write into
`machine_status`, `telemetry`, and `production` (or map its own tables to them — see
Seam #1). Our MTConnect collector writes `machine_status`, `telemetry`,
`quality_measurements`. OEE is computed into `oee_intervals`.

```
machines(id, slug UNIQUE, name, type, kind, zone, vendor, source, config jsonb)
machine_status(machine_id, ts, status)               -- status ∈ run|sb|off
telemetry(machine_id, ts, payload jsonb)             -- latest live snapshot (kind-specific)
production(machine_id, ts, good, total, part_no, program)
quality_measurements(machine_id, ts, feature, nominal, actual, tol_hi, tol_lo, result, part_no)
oee_intervals(machine_id, interval_start, interval_end, availability, performance, quality, oee)
energy_readings(ts, scope, ref, kwh, kw)             -- scope ∈ 'area'|'machine'
```

`telemetry.payload` is the **kind-specific metrics blob** (see §4). Keeping it as JSONB
means the external collector and the MTConnect collector can both write without schema
churn, and the API forwards it verbatim.

---

## 2. REST API (FastAPI)

| Method | Path | Returns |
|---|---|---|
| GET | `/api/machines` | array of `MachineSummary` (identity + status + key metric) |
| GET | `/api/machines/{slug}` | full `MachineSnapshot` |
| GET | `/api/machines/{slug}/history?metric=&from=&to=` | `[{ts, value}]` |
| GET | `/api/oee/{slug}?date=YYYY-MM-DD` | `{availability, performance, quality, oee, trend:[…]}` |
| GET | `/api/energy?date=YYYY-MM-DD` | `{today, month, peak, co2, areas:[…], trend:[…]}` |
| WS  | `/ws` | live stream (see §3) |

## 3. WebSocket protocol
On connect the server sends a full snapshot, then incremental updates:
```jsonc
// server → client, on connect
{ "type": "snapshot", "machines": [ MachineSnapshot, … ] }

// server → client, on each NOTIFY (one machine changed)
{ "type": "update", "slug": "gut-feeler", "snapshot": MachineSnapshot }
```
Server implementation: FastAPI holds a set of WS connections; a background task runs
`LISTEN telemetry;` on a dedicated asyncpg connection. Each `NOTIFY` payload carries the
changed machine's `slug`; the task loads that machine's latest snapshot and broadcasts an
`update`. Client auto-reconnects (exponential backoff, cap ~10s) and treats the next
`snapshot` as the source of truth.

---

## 4. MachineSnapshot (the UI object)

```ts
type Status = 'run' | 'sb' | 'off';
type Kind = 'cnc' | 'cmm' | 'robot' | 'press' | 'pack' | 'amr';

interface MachineSnapshot {
  slug: string; name: string; type: string; kind: Kind;
  zone: string; status: Status; updatedAt: string; // ISO
  rh: number; ut: number; kw: number;              // run hours, utilization %, power kW
  metrics: CncMetrics | CmmMetrics | RobotMetrics | PressMetrics | PackMetrics | AmrMetrics;
  oee?: { A: number; P: number; Q: number };       // cnc machines that compute OEE
}
```

Kind-specific `metrics` (field names taken verbatim from `ef-machine-detail.js`):

```ts
interface CncMetrics {
  prog: string; part: string; tool: string;
  rpm: number; rpmMax: number; feed: number; ovr: number; load?: number;
  ax: { X: number; Y: number; Z: number; B?: number; C?: number };
  good: number; total: number; cmm?: string;       // cmm = quality source name
}
interface CmmMetrics {
  // One-to-one with the Mitutoyo agent's MTConnect /current data items
  // (kawan-lama-monitoring/collector/adapters/sample_mtconnect.xml).
  exec: string;       // Execution: ACTIVE / READY / …
  mode: string;       // ControllerMode: AUTOMATIC / MANUAL
  funcMode: string;   // FunctionalMode: PRODUCTION / …
  prog: string;       // part program name
  part: string;       // part name
  serial: string;     // part serial number
  temp: number;       // current part temperature °C
  charAll: number;    // characteristics measured (PartCount ALL)
  charGood: number;   // in tolerance (PartCount GOOD)
  charBad: number;    // out of tolerance (PartCount BAD)
  passRate: number;   // derived good/all, 0–100
  startTime: string;  // measurement start (ISO, '' when not set)
  endTime: string;    // measurement end (ISO, '' while measuring)
  errorText: string;  // error details message
  condition: string;  // motion program condition: Normal / Warning / Fault
}
interface RobotMetrics {
  mode: string; prog: string; cycle: number; payload: number; payloadMax: number;
  reach: number; speedPct: number; cycles: number;
  ax: { J1: number; J2: number; J3: number; J4: number; J5: number; J6: number };
}
interface PressMetrics {
  prog: string; part: string; tonnage: number; tonMax: number;
  angle: number; bends: number; bendDone: number; bentToday: number; strokes: number;
}
interface PackMetrics {
  rate: number; rateMax: number; today: number; target: number; jamRate: number; sealTemp: number;
}
interface AmrMetrics {
  battery: number; speed: number; speedMax: number; payload: number; payloadMax: number;
  mission: string; missions: number; dist: number;
}
```

The API builds `MachineSnapshot` by joining `machines` + latest `machine_status` + latest
`telemetry.payload` (+ latest `oee_intervals` for cnc). The `payload` JSONB should already
hold the kind-specific `metrics` object.

---

## 5. OEE computation (server-side, scheduled ~1/min)
```
Availability = run_time / planned_time
Performance  = (ideal_cycle_time * good_count) / run_time
Quality      = good / total            # good/total from CMM OK/NG feedback
OEE          = Availability * Performance * Quality
```
Write a row to `oee_intervals` per machine per minute; the `/api/oee` trend reads the
day's rows. `planned_time` and `ideal_cycle_time` come from `machines.config` (per machine).

---

## ⚠ Integration seams (fill these in with real data)

### Seam #1 — External CNC collector → canonical tables
Your external collector already writes CNC data to Postgres in an **unknown schema**.
Two options:
- **A (preferred):** point/transform it to write `machine_status`, `telemetry`
  (payload = `CncMetrics`), and `production` directly.
- **B:** leave its tables as-is and create SQL **views** that map them to the canonical
  shape, e.g.:
  ```sql
  CREATE VIEW telemetry AS
  SELECT m.id AS machine_id, x.captured_at AS ts,
         jsonb_build_object('prog', x.program, 'part', x.part_no, 'tool', x.tool,
           'rpm', x.spindle_rpm, 'rpmMax', 12000, 'feed', x.feed, 'ovr', x.feed_ovr,
           'ax', jsonb_build_object('X', x.pos_x, 'Y', x.pos_y, 'Z', x.pos_z),
           'good', x.good_count, 'total', x.total_count) AS payload
  FROM ext_cnc_live x JOIN machines m ON m.slug = x.machine_code;
  ```
  > **To finish this seam, share the external collector's table/column names.**
  Also add an `AFTER INSERT` trigger on its table to `NOTIFY telemetry, '<slug>'` so live
  push works (see `db/schema.sql` for the trigger to copy).

### Seam #2 — MTConnect parser (Mitutoyo CMM) — DONE 2026-06-12
`collector/adapters/mtconnect.py` polls the agent's `/current` endpoint and calls
`parse_mtconnect(xml) -> CmmMetrics + status`. Implemented against a real capture
(`collector/adapters/sample_mtconnect.xml`); agent at `http://DESKTOP-SKNCBMI:5000`
(`CMM_MTCONNECT_URL` in `.env`). The agent publishes execution/mode/program/part/serial,
characteristic pass-fail counts, part temperature and measurement process times — but no
per-feature nominal/actual values, so `quality_measurements` stays empty for now.

### Seam #3 — Energy data source
The Energy page reads `energy_readings`. Decide the source (likely the same external
collector, or Modbus-TCP power meters). Until then, a small `collector/adapters/mock_energy.py`
can populate it so the page renders. Point it at the real source when known.
