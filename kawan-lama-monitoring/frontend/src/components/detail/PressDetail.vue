<script setup lang="ts">
import { computed } from 'vue'
import type { MachineSnapshot } from '@/lib/types'
import type { MachineConfig } from '@/machines.config'
import OeeDonut from '@/components/OeeDonut.vue'
import StatusTimeline from '@/components/StatusTimeline.vue'

const props = defineProps<{ snap: MachineSnapshot; config: MachineConfig }>()
const m = computed(() => props.snap.metrics as any)

const tonMax = computed(() => m.value?.tonMax ?? (props.config.config as any)?.tonMax ?? 170)
const tonPct = computed(() => Math.min(100, ((m.value?.tonnage ?? 0) / tonMax.value) * 100).toFixed(0))
const bendProgress = computed(() => {
  const done = m.value?.bendDone ?? 0
  const total = m.value?.bends ?? 1
  return Math.min(100, done / total * 100)
})
</script>

<template>
  <!-- Primary: tonnage bar + program info -->
  <div class="md-panel">
    <div class="md-phead">Press Brake Live Data</div>

    <div class="spindle-box" style="margin-bottom:16px">
      <div class="sb-top">
        <span class="sb-l">Tonnage</span>
        <span class="sb-load">Max <b>{{ tonMax }} ton</b></span>
      </div>
      <div class="sb-rpm">{{ (m?.tonnage ?? 0).toFixed(0) }}<small>ton</small></div>
      <div class="sb-bar"><i :style="`width:${tonPct}%`"></i></div>
    </div>

    <div class="kv2" style="margin-bottom:14px">
      <div class="kv"><div class="l">Program</div><div class="v">{{ m?.prog ?? '—' }}</div></div>
      <div class="kv"><div class="l">Part No.</div><div class="v">{{ m?.part ?? '—' }}</div></div>
      <div class="kv"><div class="l">Bend Angle</div><div class="v">{{ m?.angle ?? 0 }}<small style="font-size:10px;color:var(--muted);margin-left:2px">°</small></div></div>
      <div class="kv"><div class="l">Strokes Today</div><div class="v" style="color:var(--green)">{{ m?.strokes ?? 0 }}</div></div>
    </div>

    <div class="blk-t" style="margin-bottom:8px">Bend Progress (current part)</div>
    <div class="spindle-box">
      <div class="sb-top">
        <span class="sb-l">{{ m?.bendDone ?? 0 }} / {{ m?.bends ?? 0 }} bends</span>
        <span class="sb-load"><b>{{ bendProgress.toFixed(0) }}%</b></span>
      </div>
      <div class="sb-bar green" style="margin-top:8px"><i :style="`width:${bendProgress}%`"></i></div>
    </div>

    <StatusTimeline :machineSlug="snap.slug" :rh="snap.rh" />
  </div>

  <!-- Secondary: OEE + bent today -->
  <div class="md-panel">
    <div class="md-phead">Production Summary</div>
    <div class="oee-mini">
      <OeeDonut :value="snap.ut * 100" label="UTIL" />
    </div>
    <div style="margin-top:16px">
      <div class="big-stat">
        <div class="bs-v">{{ m?.bentToday ?? 0 }}<i>pcs</i></div>
        <div class="bs-l">Parts Bent Today</div>
      </div>
    </div>
  </div>
</template>
