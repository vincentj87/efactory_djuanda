<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { fetchAvailability } from '@/lib/api'

// `rh` kept for backwards-compat with callers; the timeline is now derived from
// real status history in efactory.machine_status, not synthesized from runtime.
const props = defineProps<{ machineSlug: string; rh?: number }>()

const segments = ref<{ status: string; pct: number }[]>([])
const HOURS = ['00:00', '04:00', '08:00', '12:00', '16:00', '20:00', '24:00']

onMounted(async () => {
  try {
    const d = await fetchAvailability(props.machineSlug)
    segments.value = d.segments ?? []
  } catch { /* leave empty → bar renders blank until data arrives */ }
})

const segColor: Record<string, string> = {
  run: 'var(--green)',
  sb:  'var(--amber)',
  off: 'var(--inset)',
}
</script>

<template>
  <div class="md-timeline">
    <div class="tl-head">
      <span class="blk-t" style="margin-bottom:0">Today Availability</span>
      <div class="tl-legend">
        <span><i style="background:var(--green)"></i>Running</span>
        <span><i style="background:var(--amber)"></i>Standby</span>
        <span><i style="background:var(--inset);border:1px solid var(--line)"></i>Off</span>
      </div>
    </div>
    <div class="tl-bar">
      <div
        v-for="(seg, i) in segments" :key="i"
        :style="`width:${seg.pct*100}%;background:${segColor[seg.status]}`"
      ></div>
    </div>
    <div class="tl-ticks">
      <span v-for="h in HOURS" :key="h">{{ h }}</span>
    </div>
  </div>
</template>
