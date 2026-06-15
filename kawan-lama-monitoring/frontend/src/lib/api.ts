const BASE = import.meta.env.DEV
  ? ''
  : (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')

async function get(path: string) {
  const res = await fetch(`${BASE}${path}`)
  if (!res.ok) throw new Error(`${res.status} ${path}`)
  return res.json()
}

export const fetchMachines     = ()                         => get('/api/machines')
export const fetchMachine      = (slug: string)             => get(`/api/machines/${slug}`)
export const fetchOee          = (slug: string, date = '')  => get(`/api/oee/${slug}${date ? `?date=${date}` : ''}`)
export const fetchAvailability = (slug: string, date = '')  => get(`/api/machines/${slug}/availability${date ? `?date=${date}` : ''}`)
export const fetchEnergy       = (date = '')                => get(`/api/energy${date ? `?date=${date}` : ''}`)
/** Telemetry history of one metric; bucket (s) averages server-side (numeric metrics). */
export const fetchHistory      = (slug: string, metric: string, from = '', to = '', bucket = 0) =>
  get(`/api/machines/${slug}/history?metric=${encodeURIComponent(metric)}` +
      (from ? `&from=${encodeURIComponent(from)}` : '') +
      (to ? `&to=${encodeURIComponent(to)}` : '') +
      (bucket ? `&bucket=${bucket}` : ''))

// Per-machine-type structure (efactory views; see db/schema.sql)
export const fetchStatus           = ()                        => get('/api/status')
export const fetchStatusByKind     = ()                        => get('/api/status/by-kind')
export const fetchProduction       = (slug: string, date = '') => get(`/api/production/${slug}${date ? `?date=${date}` : ''}`)
export const fetchProductionByKind = ()                        => get('/api/production/by-kind')
export const fetchOeeByKind        = ()                        => get('/api/oee/by-kind')
