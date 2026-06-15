<script setup lang="ts">
import { computed } from 'vue'
import type { MachineSnapshot } from '@/lib/types'
import type { MachineConfig } from '@/machines.config'
import OeeDonut from '@/components/OeeDonut.vue'
import StatusTimeline from '@/components/StatusTimeline.vue'

const props = defineProps<{ snap: MachineSnapshot; config: MachineConfig }>()
const m = computed(() => props.snap.metrics as any)

const joints = computed(() => {
  const ax = m.value?.ax ?? {}
  return ['J1','J2','J3','J4','J5','J6'].map(j => ({
    name: j, val: `${(ax[j] ?? 0).toFixed(1)}°`
  }))
})

const payloadPct = computed(() => {
  const pmax = m.value?.payloadMax ?? (props.config.config as any)?.payloadMax ?? 35
  return Math.min(100, (m.value?.payload ?? 0) / pmax * 100)
})
</script>

<template>
  <!-- Primary: joint angles + motion stats -->
  <div class="md-panel">
    <div class="md-phead">Kinematics</div>
    <div class="kv2" style="margin-bottom:16px">
      <div class="kv"><div class="l">Mode</div><div class="v">{{ m?.mode ?? '—' }}</div></div>
      <div class="kv"><div class="l">Program</div><div class="v">{{ m?.prog ?? '—' }}</div></div>
      <div class="kv"><div class="l">Cycle Time</div><div class="v">{{ m?.cycle ?? 0 }}<small style="font-size:10px;color:var(--muted);margin-left:3px">s</small></div></div>
      <div class="kv"><div class="l">Speed</div><div class="v">{{ m?.speedPct ?? 0 }}<small style="font-size:10px;color:var(--muted);margin-left:3px">%</small></div></div>
      <div class="kv"><div class="l">Cycles Today</div><div class="v" style="color:var(--green)">{{ m?.cycles ?? 0 }}</div></div>
      <div class="kv"><div class="l">Reach</div><div class="v">{{ m?.reach ?? 0 }}<small style="font-size:10px;color:var(--muted);margin-left:3px">m</small></div></div>
    </div>

    <div class="blk-t" style="margin-bottom:10px">Joint Angles</div>
    <div class="joints">
      <div class="joint" v-for="j in joints" :key="j.name">
        <span class="jn">{{ j.name }}</span>
        <span class="jv">{{ j.val }}</span>
      </div>
    </div>

    <StatusTimeline :machineSlug="snap.slug" :rh="snap.rh" />
  </div>

  <!-- Secondary: payload + utilization donut -->
  <div class="md-panel">
    <div class="md-phead">Load &amp; Utilization</div>
    <div class="oee-mini">
      <OeeDonut :value="snap.ut * 100" label="UTIL" />
    </div>
    <div style="margin-top:16px;display:flex;flex-direction:column;gap:11px">
      <div class="blk-t" style="margin-bottom:4px">Payload</div>
      <div class="spindle-box">
        <div class="sb-top">
          <span class="sb-l">Current Load</span>
          <span class="sb-load"><b>{{ (m?.payload ?? 0).toFixed(1) }} kg</b></span>
        </div>
        <div class="sb-rpm" style="font-size:28px">{{ (m?.payload ?? 0).toFixed(1) }}<small>kg</small></div>
        <div class="sb-bar green"><i :style="`width:${payloadPct.toFixed(0)}%`"></i></div>
      </div>
    </div>
  </div>
</template>
