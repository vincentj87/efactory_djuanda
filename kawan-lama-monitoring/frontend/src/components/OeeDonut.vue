<script setup lang="ts">
import { computed } from 'vue'
import { useChartTheme } from '@/lib/chartTheme'

// One donut, identical everywhere. Hand-rolled SVG ring (no chart library):
// the geometry is pure arithmetic on the `size` prop, so placement and ring
// thickness can never drift with container measuring, themes, or load timing.
const props = withDefaults(
  defineProps<{ value: number; label?: string; size?: number }>(),
  { size: 150 },
)

const { colors } = useChartTheme()

const pct = computed(() => Math.min(100, Math.max(0, props.value ?? 0)))
const ringColor = computed(() =>
  pct.value >= 80 ? colors.green : pct.value >= 60 ? colors.amber : colors.off,
)

// Ring thickness = 14% of diameter (same proportions as the old 72% hollow).
const th = computed(() => Math.max(8, Math.round(props.size * 0.08)))
const c = computed(() => props.size / 2)
const r = computed(() => (props.size - th.value) / 2.2)
const circ = computed(() => 2 * Math.PI * r.value)
const dash = computed(() => `${(circ.value * pct.value) / 100} ${circ.value}`)
</script>

<template>
  <div class="donut" :style="`width:${size}px;height:${size}px`">
    <svg :width="size" :height="size" :viewBox="`0 0 ${size} ${size}`">
      <circle
        :cx="c" :cy="c" :r="r"
        fill="none" :stroke="colors.line" :stroke-width="th"
      />
      <circle
        v-if="pct > 0"
        class="arc"
        :cx="c" :cy="c" :r="r"
        fill="none" :stroke="ringColor" :stroke-width="th"
        stroke-linecap="round" :stroke-dasharray="dash"
        :transform="`rotate(-90 ${c} ${c})`"
      />
    </svg>
    <div class="ctr">
      <span class="v" :style="`font-size:${Math.round(size * 0.29)}px`">
        {{ Math.round(pct) }}<span class="pct" :style="`font-size:${Math.round(size * 0.13)}px`">%</span>
      </span>
      <span class="l" :style="`font-size:${Math.round(size * 0.065)}px`">{{ label ?? 'OEE' }}</span>
    </div>
  </div>
</template>

<style scoped>
/* svg sizing comes from base.css (.donut svg { width/height: 100% }) */
.arc { transition: stroke-dasharray .8s cubic-bezier(.4, 0, .2, 1), stroke .3s ease; }
</style>
