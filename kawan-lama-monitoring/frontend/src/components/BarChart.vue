<script setup lang="ts">
import { computed } from 'vue'
import VueApexCharts from 'vue3-apexcharts'
import { useChartTheme, resolveColor } from '@/lib/chartTheme'

interface Bar { name: string; value: number; color?: string }

const props = defineProps<{ bars: Bar[]; color?: string }>()

const { colors, mode } = useChartTheme()

const barColors = computed(() =>
  props.bars.map(b => resolveColor(b.color ?? props.color, colors.green)),
)

const series = computed(() => [{
  name: 'Value',
  data: props.bars.map(b => Math.round(b.value * 100) / 100),
}])

const options = computed(() => ({
  chart: {
    type: 'bar' as const,
    background: 'transparent',
    sparkline: { enabled: true },
    fontFamily: 'inherit',
    animations: { enabled: true, easing: 'easeinout' as const, speed: 600 },
  },
  colors: barColors.value,
  plotOptions: {
    bar: {
      distributed: true,
      borderRadius: 3,
      borderRadiusApplication: 'end' as const,
      columnWidth: '62%',
    },
  },
  fill: {
    type: 'gradient',
    gradient: {
      shade: 'dark',
      type: 'vertical',
      shadeIntensity: 0.2,
      opacityFrom: 0.95,
      opacityTo: 0.18,
      stops: [0, 100],
    },
  },
  states: { hover: { filter: { type: 'lighten', value: 0.12 } } },
  legend: { show: false },
  dataLabels: { enabled: false },
  xaxis: {
    categories: props.bars.map(b => b.name),
    labels: { show: false },
    axisBorder: { show: false },
    axisTicks: { show: false },
  },
  yaxis: { labels: { show: false } },
  grid: { show: false, padding: { top: 0, right: 0, bottom: 0, left: 0 } },
  tooltip: {
    theme: mode.mode === 'light' ? 'light' : 'dark',
    x: { show: true },
    y: { formatter: (v: number) => v.toFixed(1) },
  },
}))
</script>

<template>
  <VueApexCharts
    type="bar"
    width="100%"
    height="100%"
    :options="options"
    :series="series"
  />
</template>
