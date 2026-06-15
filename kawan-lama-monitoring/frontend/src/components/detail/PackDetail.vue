<script setup lang="ts">
import { computed } from 'vue'
import type { MachineSnapshot } from '@/lib/types'
import type { MachineConfig } from '@/machines.config'
import OeeDonut from '@/components/OeeDonut.vue'
import StatusTimeline from '@/components/StatusTimeline.vue'

const props = defineProps<{ snap: MachineSnapshot; config: MachineConfig }>()
const m = computed(() => props.snap.metrics as any)

const rateMax = computed(() => m.value?.rateMax ?? (props.config.config as any)?.rateMax ?? 42)
const ratePct = computed(() => Math.min(100, ((m.value?.rate ?? 0) / rateMax.value) * 100).toFixed(0))
const targetPct = computed(() => {
  const target = m.value?.target ?? (props.config.config as any)?.target ?? 240
  return Math.min(100, ((m.value?.today ?? 0) / target) * 100).toFixed(0)
})
</script>

<template>
  <!-- Primary: throughput -->
  <div class="md-panel">
    <div class="md-phead">Packaging Line Live Data</div>

    <div class="spindle-box" style="margin-bottom:16px">
      <div class="sb-top">
        <span class="sb-l">Throughput Rate</span>
        <span class="sb-load">Max <b>{{ rateMax }} pcs/min</b></span>
      </div>
      <div class="sb-rpm">{{ (m?.rate ?? 0).toFixed(1) }}<small>pcs/min</small></div>
      <div class="sb-bar green"><i :style="`width:${ratePct}%`"></i></div>
    </div>

    <div class="kv2 wide" style="margin-bottom:14px">
      <div class="kv"><div class="l">Today Output</div><div class="v" style="color:var(--green)">{{ m?.today ?? 0 }}</div></div>
      <div class="kv"><div class="l">Target</div><div class="v">{{ m?.target ?? 0 }}</div></div>
      <div class="kv"><div class="l">Jam Rate</div><div class="v" style="color:var(--amber)">{{ m?.jamRate != null ? (m.jamRate*100).toFixed(1)+'%' : '—' }}</div></div>
    </div>

    <div class="blk-t" style="margin-bottom:8px">Daily Target Progress</div>
    <div class="spindle-box">
      <div class="sb-top">
        <span class="sb-l">{{ m?.today ?? 0 }} / {{ m?.target ?? 0 }} pcs</span>
        <span class="sb-load"><b>{{ targetPct }}%</b></span>
      </div>
      <div class="sb-bar green" style="margin-top:8px"><i :style="`width:${targetPct}%`"></i></div>
    </div>

    <div class="kv2" style="margin-top:14px">
      <div class="kv"><div class="l">Seal Temperature</div><div class="v">{{ m?.sealTemp ?? 0 }}<small style="font-size:10px;color:var(--muted);margin-left:2px">°C</small></div></div>
    </div>

    <StatusTimeline :machineSlug="snap.slug" :rh="snap.rh" />
  </div>

  <!-- Secondary: OEE / utilization -->
  <div class="md-panel">
    <div class="md-phead">Efficiency</div>
    <div class="oee-mini">
      <OeeDonut :value="snap.ut * 100" label="UTIL" />
    </div>
    <div style="margin-top:16px">
      <div class="big-stat">
        <div class="bs-v">{{ m?.today ?? 0 }}<i>pcs</i></div>
        <div class="bs-l">Units Packed Today</div>
      </div>
    </div>
  </div>
</template>
