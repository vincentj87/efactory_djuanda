<script setup lang="ts">
import { computed } from 'vue'
import VueApexCharts from 'vue3-apexcharts'
import { useChartTheme, resolveColor } from '@/lib/chartTheme'

interface Point { ts: string; value: number }

const props = defineProps<{
  points: Point[]
  color?: string
  fill?: boolean
  // Opt-in axes (default off → unchanged sparkline behaviour for small charts).
  showAxes?: boolean
  xTitle?: string        // x-axis legend/title, e.g. "Hour"
  yTitle?: string        // y-axis legend/title, e.g. "kWh / h"
  yUnit?: string         // appended to y tick labels + tooltip, e.g. " kWh"
  timeAxis?: boolean     // format x categories (ISO timestamps) as HH:00
}>()

const { colors, mode } = useChartTheme()

const lineColor = computed(() => resolveColor(props.color, colors.green))
const showFill = computed(() => props.fill !== false)
const axes = computed(() => props.showAxes === true)

// Format at the data level (categories), not via an Apex label formatter:
// vue3-apexcharts drops function props from the reactive options, so formatters
// silently don't run — plain data (categories, decimalsInFloat) always does.
function fmtHour(ts: string): string {
  const d = new Date(ts)
  if (Number.isNaN(d.getTime())) return ts
  return `${d.getHours().toString().padStart(2, '0')}:00`
}

const axisLabelStyle = computed(() => ({ colors: colors.muted, fontSize: '11px', fontWeight: 500 }))
const axisTitleStyle = computed(() => ({ color: colors.muted, fontSize: '11px', fontWeight: 600 }))

const series = computed(() => [{
  name: props.yTitle || 'Value',
  data: props.points.map(p => Math.round(p.value * 100) / 100),
}])

const options = computed(() => ({
  chart: {
    type: 'area' as const,
    background: 'transparent',
    toolbar: { show: false },
    zoom: { enabled: false },
    fontFamily: 'inherit',
    animations: { enabled: true, easing: 'easeinout' as const, speed: 650 },
    dropShadow: {
      enabled: true, top: 3, left: 0, blur: 6, opacity: 0.35, color: lineColor.value,
    },
    parentHeightOffset: 0,
  },
  colors: [lineColor.value],
  dataLabels: { enabled: false },
  stroke: { curve: 'smooth' as const, width: 2.5, lineCap: 'round' as const },
  fill: showFill.value
    ? {
        type: 'gradient',
        gradient: {
          shadeIntensity: 1,
          opacityFrom: 0.34,
          opacityTo: 0.02,
          stops: [0, 95],
        },
      }
    : { type: 'solid', opacity: 0 },
  grid: {
    borderColor: colors.line,
    strokeDashArray: 0,
    xaxis: { lines: { show: false } },
    yaxis: { lines: { show: true } },
    padding: axes.value
      ? { top: 4, right: 12, bottom: 4, left: 8 }
      : { top: 4, right: 4, bottom: 0, left: 4 },
  },
  xaxis: {
    categories: props.timeAxis
      ? props.points.map(p => fmtHour(p.ts))
      : props.points.map(p => p.ts),
    labels: {
      show: axes.value,
      rotate: 0,
      rotateAlways: false,
      hideOverlappingLabels: true,
      style: axisLabelStyle.value,
    },
    axisBorder: { show: axes.value, color: colors.line },
    axisTicks: { show: axes.value, color: colors.line },
    tooltip: { enabled: false },
    title: axes.value && props.xTitle
      ? { text: props.xTitle, style: axisTitleStyle.value }
      : undefined,
    crosshairs: { stroke: { color: colors.muted, dashArray: 3 } },
  },
  yaxis: {
    decimalsInFloat: 0,
    labels: {
      show: axes.value,
      style: axisLabelStyle.value,
    },
    title: axes.value && props.yTitle
      ? { text: props.yTitle, style: axisTitleStyle.value }
      : undefined,
  },
  markers: { size: 0, hover: { size: 4 }, strokeWidth: 0, colors: [lineColor.value] },
  tooltip: {
    theme: mode.mode === 'light' ? 'light' : 'dark',
    x: { show: true },
    y: { formatter: (v: number) => `${v.toFixed(1)}${props.yUnit ?? ''}` },
  },
  noData: { text: 'No data', style: { color: colors.muted, fontSize: '12px' } },
}))
</script>

<template>
  <VueApexCharts
    type="area"
    width="100%"
    height="100%"
    :options="options"
    :series="series"
  />
</template>
