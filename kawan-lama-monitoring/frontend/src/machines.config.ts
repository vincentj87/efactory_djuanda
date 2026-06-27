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
  { slug: 'fanuc-robot',     name: 'FANUC Robot',              type: '6-Axis Articulated Robot',         kind: 'robot', zone: 'Demo Hall · Top 1',        vendor: 'FANUC',      source: 'external',   x: 25.5, y: 30.5, config: { payloadMax: 35, reach: 1.81 } },
  { slug: 'trubend',         name: 'MC1-63TON YSD',            type: 'Press · 63 ton',                   kind: 'press', zone: 'Demo Hall · Top 2',        vendor: 'YSD',        source: 'external',   x: 40.0, y: 30.5, config: { tonMax: 63 } },
  { slug: 'packaging',       name: 'HGN31/8 YSD',              type: 'Hydraulic Press · HGN31/8',        kind: 'press', zone: 'Demo Hall · Top 3',        vendor: 'YSD',        source: 'external',   x: 54.5, y: 30.5, config: { tonMax: 80 } },
  { slug: 'mv1200s',         name: 'MV1200S MITSUBISHI',       type: 'MV1200S · Wire-cut EDM',           kind: 'robot', zone: 'Demo Hall · Top 4',        vendor: 'Mitsubishi', source: 'mtconnect',  x: 69.0, y: 30.5, config: { endpoint: 'http://192.168.0.180:5000', realLogging: 'mv1200s' } },
  { slug: 'mitutoyo-cmm',   name: 'Mitutoyo Crysta-Apex S',   type: 'CNC Coordinate Measuring Machine', kind: 'cmm',   zone: 'R. Lab · Mitutoyo',        vendor: 'Mitutoyo',   source: 'mtconnect',  x: 86.5, y: 24.4, config: { endpoint: 'http://DESKTOP-SKNCBMI:5000', device: 'Local Device', pollMs: 1000 } },
  { slug: 'mazak-vcn530',    name: 'TLS 2000 TONGTAI',         type: 'TLS-2000 Turning Center',          kind: 'cnc',   zone: 'Demo Hall · Bot 1',        vendor: 'Tongtai',    source: 'external',   x: 25.5, y: 66.0, config: { plannedTime: 480, idealCycle: 36.0, rpmMax: 10000 } },
  { slug: 'mazak-integrex',  name: 'QTE300MY SG-500U MAZAK',   type: 'QTE-300MY Turning Center',         kind: 'cnc',   zone: 'Demo Hall · Bot 2',        vendor: 'Mazak',      source: 'external',   x: 40.0, y: 66.0, config: { plannedTime: 480, idealCycle: 42.0, rpmMax: 12000 } },
  { slug: 'feeler-vmx-1020', name: 'Feeler VMX-1020',          type: 'VMX-1020 Vertical Machining Center', kind: 'cnc', zone: 'Demo Hall · Bot 3',        vendor: 'Feeler',     source: 'external',   x: 54.5, y: 66.0, config: { plannedTime: 480, idealCycle: 28.0, rpmMax: 12000, qualitySource: 'mitutoyo-cmm', realLogging: 'vmx1020' }, focus: true },
  { slug: 'gut-vmc1160',     name: 'GUT VMC1160',              type: 'VMC1160 Vertical Machining Center', kind: 'cnc',  zone: 'Demo Hall · Bot 4',        vendor: 'GUT',        source: 'external',   x: 69.0, y: 66.0, config: { plannedTime: 480, idealCycle: 30.0, rpmMax: 10000, realLogging: 'vmc1160' } },
]

export const ENERGY_AREAS = ['Office Area', 'Showroom Atas', 'Showroom Bawah']
