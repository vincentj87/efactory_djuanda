<script setup lang="ts">
import { computed } from 'vue'
import VueApexCharts from 'vue3-apexcharts'
import { useChartTheme, resolveColor } from '@/lib/chartTheme'

interface Point { ts: string; value: number }

const props = defineProps<{
  points: Point[]
  color?: string
  fill?: boolean
}>()

const { colors, mode } = useChartTheme()

const lineColor = computed(() => resolveColor(props.color, colors.green))
const showFill = computed(() => props.fill !== false)

const series = computed(() => [{
  name: 'Value',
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
    padding: { top: 4, right: 4, bottom: 0, left: 4 },
  },
  xaxis: {
    categories: props.points.map(p => p.ts),
    labels: { show: false },
    axisBorder: { show: false },
    axisTicks: { show: false },
    tooltip: { enabled: false },
    crosshairs: { stroke: { color: colors.muted, dashArray: 3 } },
  },
  yaxis: { labels: { show: false } },
  markers: { size: 0, hover: { size: 4 }, strokeWidth: 0, colors: [lineColor.value] },
  tooltip: {
    theme: mode.mode === 'light' ? 'light' : 'dark',
    x: { show: true },
    y: { formatter: (v: number) => v.toFixed(1) },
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
