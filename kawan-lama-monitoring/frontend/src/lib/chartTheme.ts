import { reactive, watch } from 'vue'
import { useThemeStore } from '@/stores/theme'

/**
 * ApexCharts needs concrete color strings (it renders to SVG via JS config), not
 * CSS `var(--x)` references. This composable resolves the dashboard's design
 * tokens to live values and re-resolves them whenever the dark/light theme flips,
 * so every chart restyles in lockstep with the rest of the UI.
 */

const TOKENS = [
  'green', 'amber', 'red', 'off', 'steel',
  'line', 'line-soft', 'muted', 'muted-2', 'ink', 'panel',
] as const

type Token = (typeof TOKENS)[number]
export type ChartColors = Record<Token, string>

function readVar(name: string): string {
  const v = getComputedStyle(document.documentElement)
    .getPropertyValue(name)
    .trim()
  return v || '#888'
}

function snapshot(): ChartColors {
  const out = {} as ChartColors
  for (const t of TOKENS) out[t] = readVar(`--${t}`)
  return out
}

export function useChartTheme() {
  const theme = useThemeStore()
  const colors = reactive(snapshot())

  // Re-resolve after the `data-theme` attribute swap has been applied to <html>.
  watch(
    () => theme.mode,
    () => requestAnimationFrame(() => Object.assign(colors, snapshot())),
  )

  return { colors, mode: theme }
}

/** Resolve `var(--x)` (or a bare token like `green`) to a concrete color. */
export function resolveColor(input: string | undefined, fallback = '#34C36B'): string {
  if (!input) return fallback
  const m = input.match(/var\(\s*(--[\w-]+)\s*\)/)
  if (m) return readVar(m[1])
  if (input.startsWith('--')) return readVar(input)
  if (/^[a-z-]+$/i.test(input)) {
    const v = readVar(`--${input}`)
    if (v && v !== '#888') return v
  }
  return input
}
