// Canonical types matching DATA_CONTRACT.md §4 exactly.

export type Status = 'run' | 'sb' | 'off'
export type Kind   = 'cnc' | 'cmm' | 'robot' | 'press' | 'pack' | 'amr'

export interface CncMetrics {
  prog: string; part: string; tool: string
  rpm: number; rpmMax: number; feed: number; ovr: number; load?: number
  ax: { X: number; Y: number; Z: number; B?: number; C?: number }
  good: number; total: number; cmm?: string
}

/** One-to-one with the Mitutoyo agent's MTConnect /current data items
 *  (collector/adapters/sample_mtconnect.xml). */
export interface CmmMetrics {
  exec: string        // Execution: ACTIVE / READY / …
  mode: string        // ControllerMode: AUTOMATIC / MANUAL
  funcMode: string    // FunctionalMode: PRODUCTION / …
  prog: string        // part program name
  part: string        // part name
  serial: string      // part serial number
  temp: number        // current part temperature °C
  charAll: number     // characteristics measured (PartCount ALL)
  charGood: number    // in tolerance (PartCount GOOD)
  charBad: number     // out of tolerance (PartCount BAD)
  passRate: number    // derived good/all, 0–100
  startTime: string   // measurement start (ISO, '' when not set)
  endTime: string     // measurement end (ISO, '' while measuring)
  errorText: string   // error details message
  condition: string   // motion program condition: Normal / Warning / Fault
}

export interface RobotMetrics {
  mode: string; prog: string; cycle: number; payload: number; payloadMax: number
  reach: number; speedPct: number; cycles: number
  ax: { J1: number; J2: number; J3: number; J4: number; J5: number; J6: number }
}

export interface PressMetrics {
  prog: string; part: string; tonnage: number; tonMax: number
  angle: number; bends: number; bendDone: number; bentToday: number; strokes: number
}

export interface PackMetrics {
  rate: number; rateMax: number; today: number; target: number; jamRate: number; sealTemp: number
}

export interface AmrMetrics {
  battery: number; speed: number; speedMax: number; payload: number; payloadMax: number
  mission: string; missions: number; dist: number
}

export type MachineMetrics =
  | CncMetrics | CmmMetrics | RobotMetrics
  | PressMetrics | PackMetrics | AmrMetrics

export interface MachineSnapshot {
  slug: string; name: string; type: string; kind: Kind
  zone: string; status: Status; updatedAt: string
  rh: number; ut: number; kw: number
  metrics: MachineMetrics
  oee?: { A: number; P: number; Q: number }
  /** Latest cumulative OK/NG from efactory.production_counts (all kinds). */
  counts?: { ok: number; ng: number; total: number; ts: string | null }
}

/** Row of /api/status — one per machine, from efactory.machine_status_current. */
export interface MachineStatusRow {
  slug: string; kind: Kind; status: Status; updatedAt: string | null
}

/** Row of /api/status/by-kind — one per machine TYPE. */
export interface StatusByKind {
  kind: Kind; machines: number; run: number; sb: number; off: number
  updatedAt: string | null
}

/** Row of /api/production/by-kind — one per machine TYPE. */
export interface OkNgByKind {
  kind: Kind; machines: number; ok: number; ng: number; total: number
  yield: number | null; updatedAt: string | null
}
