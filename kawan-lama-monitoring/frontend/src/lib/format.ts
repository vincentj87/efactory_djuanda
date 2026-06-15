export const fmtNum  = (v: number, dec = 1) => v.toFixed(dec)
export const fmtPct  = (v: number)          => `${(v * 100).toFixed(1)}%`
export const fmtKw   = (v: number)          => `${v.toFixed(1)} kW`
export const fmtRpm  = (v: number)          => Math.round(v).toLocaleString()

export function fmtRh(v: number) {
  const h = Math.floor(v)
  const m = Math.round((v - h) * 60)
  return `${h}h ${String(m).padStart(2, '0')}m`
}
