<script setup lang="ts">
import { computed } from 'vue'
import type { MachineSnapshot } from '@/lib/types'
import type { MachineConfig } from '@/machines.config'
import OeeDonut from '@/components/OeeDonut.vue'
import ApqBars from '@/components/ApqBars.vue'
import StatusTimeline from '@/components/StatusTimeline.vue'

const props = defineProps<{ snap: MachineSnapshot; config: MachineConfig }>()

const m = computed(() => props.snap.metrics as any)
const oee = computed(() => props.snap.oee ?? { A: 0, P: 0, Q: 0 })
const oeePct = computed(() => oee.value.A * oee.value.P * oee.value.Q * 100)
const rpmMax = computed(() => (props.config.config as any)?.rpmMax ?? 12000)
const rpmPct = computed(() => Math.min(100, (m.value?.rpm ?? 0) / rpmMax.value * 100).toFixed(0))

const axes = computed(() => {
  const ax = m.value?.ax ?? {}
  return [
    { label: 'X', cls: 'x', val: (ax.X ?? 0).toFixed(3) },
    { label: 'Y', cls: 'y', val: (ax.Y ?? 0).toFixed(3) },
    { label: 'Z', cls: 'z', val: (ax.Z ?? 0).toFixed(3) },
  ]
})
</script>

<template>
  <!-- Primary: DRO + Spindle + Program info -->
  <div class="md-panel">
    <div class="md-phead">Live Machining Data</div>
    <div class="cnc-grid">
      <!-- DRO -->
      <div class="dro">
        <div class="dro-row" v-for="ax in axes" :key="ax.label">
          <span :class="`dro-ax ${ax.cls}`">{{ ax.label }}</span>
          <span class="dro-val">{{ ax.val }}</span>
          <span class="dro-unit">mm</span>
        </div>
      </div>

      <!-- Right column -->
      <div class="cnc-right">
        <!-- Spindle -->
        <div class="spindle-box">
          <div class="sb-top">
            <span class="sb-l">Spindle</span>
            <span class="sb-load">Load <b>{{ m?.load ?? 0 }}%</b></span>
          </div>
          <div class="sb-rpm">{{ Math.round(m?.rpm ?? 0).toLocaleString() }}<small>rpm</small></div>
          <div :class="`sb-bar ${(m?.rpm??0)/rpmMax < 0.7 ? 'green' : ''}`">
            <i :style="`width:${rpmPct}%`"></i>
          </div>
        </div>

        <!-- Program / Part / Tool / Feed -->
        <div class="kv2">
          <div class="kv"><div class="l">Program</div><div class="v">{{ m?.prog ?? '—' }}</div></div>
          <div class="kv"><div class="l">Part No.</div><div class="v">{{ m?.part ?? '—' }}</div></div>
          <div class="kv"><div class="l">Tool</div><div class="v">{{ m?.tool ?? 'T—' }}</div></div>
          <div class="kv"><div class="l">Feed</div><div class="v">{{ m?.feed ?? 0 }}<small style="font-size:10px;color:var(--muted);margin-left:3px">mm/m</small></div></div>
        </div>

        <!-- Parts -->
        <div class="kv2">
          <div class="kv"><div class="l">Good Parts</div><div class="v" style="color:var(--green)">{{ m?.good ?? 0 }}</div></div>
          <div class="kv"><div class="l">Total Parts</div><div class="v">{{ m?.total ?? 0 }}</div></div>
        </div>
      </div>
    </div>
    <StatusTimeline :machineSlug="snap.slug" :rh="snap.rh" />
  </div>

  <!-- Secondary: OEE -->
  <div class="md-panel">
    <div class="md-phead">OEE Analysis</div>
    <div class="oee-mini">
      <OeeDonut :value="oeePct" label="OEE" />
      <ApqBars :a="oee.A" :p="oee.P" :q="oee.Q" />
    </div>
    <div style="margin-top:16px;display:flex;flex-direction:column;gap:11px">
      <div class="kv2">
        <div class="kv"><div class="l">Override</div><div class="v">{{ m?.ovr ?? 100 }}%</div></div>
        <div class="kv"><div class="l">CMM Ref</div><div class="v" style="font-size:12px">{{ m?.cmm ?? '—' }}</div></div>
      </div>
    </div>
  </div>
</template>
