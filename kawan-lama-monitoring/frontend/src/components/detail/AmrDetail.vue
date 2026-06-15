<script setup lang="ts">
import { computed } from 'vue'
import type { MachineSnapshot } from '@/lib/types'
import type { MachineConfig } from '@/machines.config'
import StatusTimeline from '@/components/StatusTimeline.vue'

const props = defineProps<{ snap: MachineSnapshot; config: MachineConfig }>()
const m = computed(() => props.snap.metrics as any)

const speedMax = computed(() => m.value?.speedMax ?? (props.config.config as any)?.speedMax ?? 1.5)
const speedPct = computed(() => Math.min(100, ((m.value?.speed ?? 0) / speedMax.value) * 100).toFixed(0))
const batteryColor = computed(() => {
  const b = m.value?.battery ?? 100
  return b > 50 ? 'var(--green)' : b > 20 ? 'var(--amber)' : 'var(--off)'
})
</script>

<template>
  <!-- Primary: mission + motion data -->
  <div class="md-panel">
    <div class="md-phead">AMR Status</div>

    <div class="big-stat" style="margin-bottom:14px">
      <div class="bs-v" style="font-size:20px;letter-spacing:.04em;color:var(--steel)">{{ m?.mission ?? 'IDLE' }}</div>
      <div class="bs-l">Current Mission</div>
    </div>

    <div class="kv2" style="margin-bottom:14px">
      <div class="kv"><div class="l">Missions Today</div><div class="v" style="color:var(--green)">{{ m?.missions ?? 0 }}</div></div>
      <div class="kv"><div class="l">Distance Today</div><div class="v">{{ (m?.dist ?? 0).toFixed(0) }}<small style="font-size:10px;color:var(--muted);margin-left:2px">m</small></div></div>
    </div>

    <div class="spindle-box" style="margin-bottom:14px">
      <div class="sb-top">
        <span class="sb-l">Speed</span>
        <span class="sb-load">Max <b>{{ speedMax }} m/s</b></span>
      </div>
      <div class="sb-rpm" style="font-size:28px">{{ (m?.speed ?? 0).toFixed(2) }}<small>m/s</small></div>
      <div class="sb-bar green"><i :style="`width:${speedPct}%`"></i></div>
    </div>

    <div class="kv2">
      <div class="kv"><div class="l">Payload</div><div class="v">{{ m?.payload ?? 0 }}<small style="font-size:10px;color:var(--muted);margin-left:2px">kg</small></div></div>
      <div class="kv"><div class="l">Max Payload</div><div class="v">{{ m?.payloadMax ?? (props.config.config as any)?.payloadMax ?? 300 }}<small style="font-size:10px;color:var(--muted);margin-left:2px">kg</small></div></div>
    </div>

    <StatusTimeline :machineSlug="snap.slug" :rh="snap.rh" />
  </div>

  <!-- Secondary: battery -->
  <div class="md-panel">
    <div class="md-phead">Power &amp; Battery</div>
    <div class="big-stat" :style="`border-color:${batteryColor}33`">
      <div class="bs-v" :style="`color:${batteryColor}`">{{ (m?.battery ?? 0).toFixed(0) }}<i>%</i></div>
      <div class="bs-l">Battery Level</div>
    </div>
    <div class="spindle-box" style="margin-top:14px">
      <div class="sb-top">
        <span class="sb-l">Battery</span>
        <span class="sb-load"><b :style="`color:${batteryColor}`">{{ (m?.battery ?? 0).toFixed(0) }}%</b></span>
      </div>
      <div class="sb-bar" :class="(m?.battery??100) > 50 ? 'green' : ''">
        <i :style="`width:${(m?.battery??0).toFixed(0)}%;background:${batteryColor}`"></i>
      </div>
    </div>
    <div class="kv2" style="margin-top:14px">
      <div class="kv"><div class="l">Power Draw</div><div class="v">{{ snap.kw.toFixed(1) }}<small style="font-size:10px;color:var(--muted);margin-left:2px">kW</small></div></div>
      <div class="kv"><div class="l">Runtime</div><div class="v">{{ snap.rh.toFixed(1) }}<small style="font-size:10px;color:var(--muted);margin-left:2px">h</small></div></div>
    </div>
  </div>
</template>
