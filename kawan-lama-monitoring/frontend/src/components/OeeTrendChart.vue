<script setup lang="ts">
import { computed } from 'vue'
import VueApexCharts from 'vue3-apexcharts'
import { useChartTheme } from '@/lib/chartTheme'

// Hourly OEE trend with its three components. Line colors match the APQ bars
// (A=green, P=steel, Q=amber) so the panel reads as one story; OEE itself is
// drawn in the ink color. Every line shares ONE stroke width on purpose.
interface Point { ts: string; value: number; A?: number; P?: number; Q?: number }

const props = defineProps<{ points: Point[] }>()

const { colors, mode } = useChartTheme()

const series = computed(() => [
  { name: 'OEE',          data: props.points.map(p => p.value ?? null) },
  { name: 'Availability', data: props.points.map(p => p.A ?? null) },
  { name: 'Performance',  data: props.points.map(p => p.P ?? null) },
  { name: 'Quality',      data: props.points.map(p => p.Q ?? null) },
])

const options = computed(() => ({
  chart: {
    type: 'line' as const,
    background: 'transparent',
    toolbar: { show: false },
    zoom: { enabled: false },
    fontFamily: 'inherit',
    animations: { enabled: true, easing: 'easeinout' as const, speed: 650 },
    parentHeightOffset: 0,
  },
  colors: [colors.ink, colors.green, colors.steel, colors.amber],
  dataLabels: { enabled: false },
  stroke: { curve: 'smooth' as const, width: 2.2, lineCap: 'round' as const },
  legend: {
    show: true,
    position: 'top' as const,
    horizontalAlign: 'center' as const,
    fontSize: '10px',
    labels: { colors: colors.muted },
    markers: { size: 4, shape: 'circle' as const, strokeWidth: 0 },
    itemMargin: { horizontal: 5 },
  },
  grid: {
    borderColor: colors.line,
    strokeDashArray: 0,
    xaxis: { lines: { show: false } },
    yaxis: { lines: { show: true } },
    padding: { top: 0, right: 8, bottom: 0, left: 4 },
  },
  xaxis: {
    categories: props.points.map(p => p.ts),
    labels: { show: true, style: { colors: colors.muted, fontSize: '10px' } },
    title: {
      text: 'Hour · Today',
      offsetY: -8,
      style: { color: colors.muted, fontSize: '10px', fontWeight: 600 },
    },
    axisBorder: { show: false },
    axisTicks: { show: false },
    tooltip: { enabled: false },
    crosshairs: { stroke: { color: colors.muted, dashArray: 3 } },
  },
  yaxis: {
    min: 0,
    max: 100,
    tickAmount: 4,
    labels: {
      show: true,
      formatter: (v: number) => `${Math.round(v)}%`,
      style: { colors: colors.muted, fontSize: '10px' },
    },
    title: {
      text: 'Percent',
      style: { color: colors.muted, fontSize: '10px', fontWeight: 600 },
    },
  },
  markers: { size: 0, hover: { size: 4 }, strokeWidth: 0 },
  tooltip: {
    theme: mode.mode === 'light' ? 'light' : 'dark',
    x: { show: true },
    y: { formatter: (v: number) => `${v?.toFixed(1)}%` },
  },
  noData: { text: 'No data', style: { color: colors.muted, fontSize: '12px' } },
}))
</script>

<template>
  <VueApexCharts
    type="line"
    width="100%"
    height="100%"
    :options="options"
    :series="series"
  />
</template>
