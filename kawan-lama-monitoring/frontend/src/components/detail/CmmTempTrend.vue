<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import ApexCharts from 'apexcharts'
import { useChartTheme, resolveColor } from '@/lib/chartTheme'
import { fetchHistory } from '@/lib/api'

// The CMM part-temperature sparkline. Instantiated directly via ApexCharts rather
// than the vue3-apexcharts wrapper: the wrapper's async init() races the reactive
// options/series it gets from a component that mounts mid-boot (after the temp
// fetch resolves, as the WS connects), leaving a sized-but-empty chart with no
// line. A direct instance we control renders reliably and we just updateSeries()
// on each poll.
const props = defineProps<{ slug: string }>()

const TEMP_WINDOW_MIN = 60
const TEMP_BUCKET_S = 30

const el = ref<HTMLElement | null>(null)
const { colors } = useChartTheme()
let chart: ApexCharts | null = null

function yRange(vals: number[]) {
  // Padded y-range so a near-constant temperature (a temperature-controlled lab)
  // reads as a calm flat line instead of a full-height sawtooth from auto-scaling.
  const finite = vals.filter(v => Number.isFinite(v))
  if (!finite.length) return { min: undefined, max: undefined }
  const mid = (Math.min(...finite) + Math.max(...finite)) / 2
  const half = Math.max(1, (Math.max(...finite) - Math.min(...finite)) * 0.75)
  return { min: Math.floor((mid - half) * 10) / 10, max: Math.ceil((mid + half) * 10) / 10 }
}

function buildOptions(pts: { ts: string; value: number }[]) {
  const line = resolveColor('var(--steel)', colors.steel)
  const data = pts.map(p => Math.round(p.value * 100) / 100)
  const { min, max } = yRange(pts.map(p => p.value))
  return {
    chart: { type: 'area', height: 150, width: '100%', background: 'transparent',
      toolbar: { show: false }, zoom: { enabled: false }, fontFamily: 'inherit',
      animations: { enabled: true, easing: 'easeinout', speed: 650 }, parentHeightOffset: 0,
      dropShadow: { enabled: true, top: 3, left: 0, blur: 6, opacity: 0.35, color: line } },
    colors: [line],
    series: [{ name: 'Temperature', data }],
    dataLabels: { enabled: false },
    stroke: { curve: 'smooth', width: 2.5, lineCap: 'round' },
    fill: { type: 'gradient', gradient: { shadeIntensity: 1, opacityFrom: 0.34, opacityTo: 0.02, stops: [0, 95] } },
    grid: { borderColor: colors.line, strokeDashArray: 0,
      xaxis: { lines: { show: false } }, yaxis: { lines: { show: true } },
      padding: { top: 4, right: 4, bottom: 0, left: 4 } },
    xaxis: { categories: pts.map(p => p.ts), labels: { show: false },
      axisBorder: { show: false }, axisTicks: { show: false }, tooltip: { enabled: false } },
    yaxis: { decimalsInFloat: 1, min, max, labels: { show: false } },
    markers: { size: 0, hover: { size: 4 } },
    tooltip: { theme: 'dark', x: { show: false }, y: { formatter: (v: number) => `${v.toFixed(2)} °C` } },
    noData: { text: 'No data', style: { color: colors.muted, fontSize: '12px' } },
  }
}

async function loadTemp() {
  let pts: { ts: string; value: number }[]
  try {
    const from = new Date(Date.now() - TEMP_WINDOW_MIN * 60_000).toISOString()
    pts = await fetchHistory(props.slug, 'temp', from, '', TEMP_BUCKET_S)
  } catch { return /* keep the last chart on a failed poll */ }
  if (!pts.length) return
  if (!chart && el.value) {
    chart = new ApexCharts(el.value, buildOptions(pts))
    chart.render()
  } else if (chart) {
    const { min, max } = yRange(pts.map(p => p.value))
    chart.updateOptions(
      { series: [{ name: 'Temperature', data: pts.map(p => Math.round(p.value * 100) / 100) }],
        xaxis: { categories: pts.map(p => p.ts) }, yaxis: { min, max } },
      false, false,
    )
  }
}

let tempTimer: ReturnType<typeof setInterval> | undefined
onMounted(() => {
  loadTemp()
  tempTimer = setInterval(loadTemp, TEMP_BUCKET_S * 1000)
})
onBeforeUnmount(() => {
  clearInterval(tempTimer)
  chart?.destroy()
  chart = null
})
</script>

<template>
  <div ref="el" class="temp-chart"></div>
</template>

<style scoped>
.temp-chart { flex: 0 0 150px; min-height: 150px; margin-bottom: 11px; }
</style>
