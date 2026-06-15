export type Kind = 'cnc' | 'cmm' | 'robot' | 'press' | 'pack' | 'amr'

export interface MachineConfig {
  slug: string
  name: string
  type: string
  kind: Kind
  zone: string
  vendor: string
  source: string
  x: number
  y: number
  config: Record<string, unknown>
  focus?: boolean
}

export const MACHINES: MachineConfig[] = [
  { slug: 'mazak-integrex',  name: 'Mazak Integrex i-200S',    type: '5-Axis Mill-Turn Center',          kind: 'cnc',   zone: 'Demo Hall · Bay 1',        vendor: 'Mazak',      source: 'external',   x: 25.5, y: 30.5, config: { plannedTime: 480, idealCycle: 42.0, rpmMax: 12000 } },
  { slug: 'mazak-vcn530',    name: 'Mazak VCN-530C',           type: 'Vertical Machining Center',        kind: 'cnc',   zone: 'Demo Hall · Bay 2',        vendor: 'Mazak',      source: 'external',   x: 40.0, y: 30.5, config: { plannedTime: 480, idealCycle: 36.0, rpmMax: 10000 } },
  { slug: 'gut-feeler',      name: 'GUT Feeler GV-403',        type: 'Vertical Machining Center',        kind: 'cnc',   zone: 'Demo Hall · Center',       vendor: 'GUT/Feeler', source: 'external',   x: 54.5, y: 30.5, config: { plannedTime: 480, idealCycle: 28.0, rpmMax: 12000, qualitySource: 'mitutoyo-cmm' }, focus: true },
  { slug: 'fanuc-robot',     name: 'FANUC Robot Cell',         type: 'M-20iD/35 · 6-Axis Articulated',  kind: 'robot', zone: 'Demo Hall · Bay 4',        vendor: 'FANUC',      source: 'external',   x: 69.0, y: 30.5, config: { payloadMax: 35, reach: 1.81 } },
  { slug: 'mitutoyo-cmm',   name: 'Mitutoyo Crysta-Apex S',   type: 'CNC Coordinate Measuring Machine', kind: 'cmm',   zone: 'R. Lab · Mitutoyo',        vendor: 'Mitutoyo',   source: 'mtconnect',  x: 86.5, y: 24.4, config: { endpoint: 'http://DESKTOP-SKNCBMI:5000', device: 'Local Device', pollMs: 1000 } },
  { slug: 'trubend',         name: 'TRUMPF TruBend 5170',      type: 'Press Brake · 170 ton',            kind: 'press', zone: 'Demo Hall · Bay 5',        vendor: 'TRUMPF',     source: 'external',   x: 25.5, y: 66.0, config: { tonMax: 170 } },
  { slug: 'panasonic-weld',  name: 'Panasonic Welding Cell',   type: 'TAWERS · 6-Axis Robotic Welding',  kind: 'robot', zone: 'Demo Hall · Bay 6',        vendor: 'Panasonic',  source: 'external',   x: 40.0, y: 66.0, config: { payloadMax: 6, reach: 1.37 } },
  { slug: 'packaging',       name: 'Auto Packaging Machine',   type: 'Carton Erect & Seal Line',         kind: 'pack',  zone: 'Demo Hall · Bay 8',        vendor: '—',          source: 'external',   x: 54.5, y: 66.0, config: { rateMax: 42, target: 240 } },
  { slug: 'pudu-amr',        name: 'PUDU AMR T300',            type: 'Autonomous Mobile Robot',          kind: 'amr',   zone: 'Floor-wide · In Transit',  vendor: 'PUDU',       source: 'external',   x: 69.0, y: 66.0, config: { payloadMax: 300, speedMax: 1.5 } },
]

export const ENERGY_AREAS = ['Office Area', 'Showroom Atas', 'Showroom Bawah']
