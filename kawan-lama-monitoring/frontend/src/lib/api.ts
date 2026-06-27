const BASE = import.meta.env.DEV
  ? ''
  : (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')

async function get(path: string) {
  const res = await fetch(`${BASE}${path}`)
  if (!res.ok) throw new Error(`${res.status} ${path}`)
  return res.json()
}

/** Host computer's wall-clock time, so the display never depends on the TV's clock. */
export const fetchServerTime   = ()                         => get('/api/time')

export const fetchMachines     = ()                         => get('/api/machines')
export const fetchMachine      = (slug: string)             => get(`/api/machines/${slug}`)
export const fetchOee          = (slug: string, date = '')  => get(`/api/oee/${slug}${date ? `?date=${date}` : ''}`)
/** VMX1020 per-day OEE history straight from public.oee_vmx1020 (floor day-picker). */
export const fetchOeeVmx1020History = (date = '')           => get(`/api/oee/vmx1020/history${date ? `?date=${date}` : ''}`)
/** Latest live machining data straight from public.loggingtable_vmx1020 (VMX-1020 detail). */
export const fetchVmx1020Live  = ()                         => get('/api/oee/vmx1020/live')
/** Latest live machining data (all 13 columns) from public.loggingtable_vmc1160 (VMC1160 detail). */
export const fetchVmc1160Live    = ()                         => get('/api/oee/vmc1160/live')
/** Recent power + spindle speed time series from public.loggingtable_vmc1160 (VMC1160 trend charts). */
export const fetchVmc1160History = (limit = 120)              => get(`/api/oee/vmc1160/history?limit=${limit}`)
/** Latest live machining data from public.loggingtable_mv1200s (MV1200S EDM detail). */
export const fetchMv1200sLive  = ()                         => get('/api/oee/mv1200s/live')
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
