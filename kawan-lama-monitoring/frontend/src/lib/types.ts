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
  plannedRep: number | null    // planned repetitions (PartCount TARGET, null when UNAVAILABLE)
  remainingRep: number | null  // remaining repetitions (PartCount REMAINING)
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

/** Mitsubishi MV1200S wire-cut EDM — decoded from its MTConnect agent's named
 *  logger registers (collector/mtconnect_edm.py). The mv1200s floor node
 *  is kind=robot, but its detail page renders the dedicated EDM panel. */
export interface EdmMetrics {
  edm: true
  job: string           // part/job name          "PANAH 4 CUT 50MM"
  material: string      // workpiece material     "STEEL"
  taper: string         // taper mode             "VARYING"
  machiningTime: string // cumulative cut time    "H:MM:SS"
  plateThk: number      // plate thickness mm     36.0
  wireDia: number       // wire diameter mm       0.25
  wireOffset: number    // wire G-offset mm       2.7710 (s_INFO_007)
  roughness: number     // surface roughness Rz   14.5 (s_INFO_010)
  wireMode: string      // wire direction         "RH" / "LH" (s_INFO_012)
  sparkMode: string     // spark mode             "BS" (s_INFO_014)
  workCoord: string     // work coordinate        "G54(4)"
  prog: string          // first program line     "( W1 FORWARD )"
  progLines: string[]   // all header lines + M-codes
  axes: Partial<Record<'X' | 'Y' | 'Z' | 'U' | 'V', number>>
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
  | CncMetrics | CmmMetrics | RobotMetrics | EdmMetrics
  | PressMetrics | PackMetrics | AmrMetrics

export interface MachineSnapshot {
  slug: string; name: string; type: string; kind: Kind
  zone: string; status: Status; updatedAt: string
  rh: number; ut: number; kw: number
  metrics: MachineMetrics
  oee?: { A: number; P: number; Q: number }
  /** Latest cumulative OK/NG from efactory.production_counts (all kinds). */
  counts?: { ok: number; ng: number; total: number; ts: string | null }
  /** Real NC operation-status (Mitsubishi-logger CNCs only), from
   *  efactory.machine_nc_status. `status` already drives the colour; `code`
   *  (AUT/HLD/…) + `label` give the exact state text. */
  nc?: { ncCode: number | null; code: string; label: string; status: Status }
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
