<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import type { MachineSnapshot } from '@/lib/types'
import type { MachineConfig } from '@/machines.config'
import OeeDonut from '@/components/OeeDonut.vue'
import ApqBars from '@/components/ApqBars.vue'
import StatusTimeline from '@/components/StatusTimeline.vue'
import TrendChart from '@/components/TrendChart.vue'
import { fetchVmc1160History, fetchVmc1160Live, fetchVmx1020Live } from '@/lib/api'

const props = defineProps<{ snap: MachineSnapshot; config: MachineConfig }>()

const m = computed(() => props.snap.metrics as any)
// Real NC operation-status (Mitsubishi CNCs only); undefined for the rest.
const nc = computed(() => props.snap.nc)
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

// ── Real VMX-1020: render the live machining data straight from
//    public.loggingtable_vmx1020 (not the mock telemetry). Driven by the
//    machine's config flag so only the Feeler VMX-1020 uses it. ──────────────
interface Vmx1020Live {
  program: string; spindleSpeed: number
  cycleTime: string; autoOpTime: string; cuttingTime: string; powerOnTime: string
  partCount: number; ncCode: number | null; ncAbbr: string; ncLabel: string
  clock: string; date: string; updatedAt: string | null
}
const realVmx = computed(() => (props.config.config as any)?.realLogging === 'vmx1020')
const live = ref<Vmx1020Live | null>(null)

// Render from the direct-DB endpoint if available, else fall back to the live
// snapshot metrics (the RealVmx1020 collector source fills the same fields from
// loggingtable_vmx1020). This keeps the panel populated whether the API live
// route or the WS snapshot updates first — never blank when one path lags.
const vmx = computed<Vmx1020Live | null>(() => {
  if (live.value) return live.value
  const mm = m.value || {}
  if (mm.cycleTime != null || mm.ncAbbr != null || mm.powerOnTime != null) {
    return {
      program: mm.prog ?? '', spindleSpeed: mm.rpm ?? 0,
      cycleTime: mm.cycleTime ?? '', autoOpTime: mm.autoOpTime ?? '',
      cuttingTime: mm.cuttingTime ?? '', powerOnTime: mm.powerOnTime ?? '',
      partCount: mm.partCount ?? 0, ncCode: mm.ncCode ?? null,
      ncAbbr: mm.ncAbbr ?? (nc.value?.code ?? ''),
      ncLabel: mm.ncLabel ?? (nc.value?.label ?? ''),
      clock: '', date: '', updatedAt: null,
    }
  }
  return null
})
const spindlePct = computed(() =>
  Math.min(100, (vmx.value?.spindleSpeed ?? 0) / rpmMax.value * 100).toFixed(0))

let timer: ReturnType<typeof setInterval> | null = null
async function pollLive() {
  try { live.value = await fetchVmx1020Live() } catch { /* keep last value on a blip */ }
}
onMounted(() => {
  if (!realVmx.value) return
  pollLive()
  timer = setInterval(pollLive, 2000)
})
onUnmounted(() => { if (timer) clearInterval(timer) })

// ── Real VMC1160: all 13 columns from public.loggingtable_vmc1160 ────────────
interface Vmc1160Live {
  program: string
  spindleSpeed: number; cmdSpindleSpeed: number
  cycleTime: string; autoOpTime: string; cuttingTime: string; powerOnTime: string
  partCount: number; ncCode: number | null; ncAbbr: string; ncLabel: string
  power: number; posX: number; posY: number; posZ: number
  updatedAt: string | null
}
const realVmc1160 = computed(() => (props.config.config as any)?.realLogging === 'vmc1160')
const vmc1160Live = ref<Vmc1160Live | null>(null)
const vmc1160 = computed<Vmc1160Live | null>(() => {
  if (vmc1160Live.value) return vmc1160Live.value
  const mm = m.value || {}
  if (mm.cycleTime != null || mm.ncAbbr != null) {
    return {
      program: mm.prog ?? '', spindleSpeed: mm.rpm ?? 0, cmdSpindleSpeed: mm.cmdRpm ?? 0,
      cycleTime: mm.cycleTime ?? '', autoOpTime: mm.autoOpTime ?? '',
      cuttingTime: mm.cuttingTime ?? '', powerOnTime: mm.powerOnTime ?? '',
      partCount: mm.partCount ?? 0, ncCode: mm.ncCode ?? null,
      ncAbbr: mm.ncAbbr ?? '', ncLabel: mm.ncLabel ?? '',
      power: mm.power ?? 0,
      posX: mm.ax?.X ?? 0, posY: mm.ax?.Y ?? 0, posZ: mm.ax?.Z ?? 0,
      updatedAt: null,
    }
  }
  return null
})
const vmc1160RpmPct = computed(() =>
  Math.min(100, (vmc1160.value?.spindleSpeed ?? 0) / ((props.config.config as any)?.rpmMax ?? 10000) * 100).toFixed(0))

let timer1160: ReturnType<typeof setInterval> | null = null
async function pollVmc1160() {
  try { vmc1160Live.value = await fetchVmc1160Live() } catch { /* keep last */ }
}
onMounted(() => {
  if (!realVmc1160.value) return
  pollVmc1160()
  timer1160 = setInterval(pollVmc1160, 2000)
})
onUnmounted(() => { if (timer1160) clearInterval(timer1160) })

interface Vmc1160HistPoint { ts: string; power: number; spindleSpeed: number }
const vmc1160History = ref<Vmc1160HistPoint[]>([])
const powerPoints    = computed(() => vmc1160History.value.map(p => ({ ts: p.ts, value: p.power })))
const spindlePoints  = computed(() => vmc1160History.value.map(p => ({ ts: p.ts, value: p.spindleSpeed })))

let timerHist: ReturnType<typeof setInterval> | null = null
async function pollVmc1160History() {
  try { vmc1160History.value = await fetchVmc1160History(120) } catch { /* keep last */ }
}
onMounted(() => {
  if (!realVmc1160.value) return
  pollVmc1160History()
  timerHist = setInterval(pollVmc1160History, 10000)
})
onUnmounted(() => { if (timerHist) clearInterval(timerHist) })
</script>

<template>
  <!-- Primary: live machining data -->
  <div class="md-panel">
    <div class="md-phead">Live Machining Data</div>

    <!-- Real VMX-1020 — synced 1:1 with loggingtable_vmx1020 -->
    <div v-if="realVmx" class="cnc-right" style="display:flex;flex-direction:column;gap:11px">
      <!-- Spindle -->
      <div class="spindle-box">
        <div class="sb-top">
          <span class="sb-l">Spindle</span>
          <span class="sb-load">NC <b>{{ vmx?.ncAbbr || '—' }}</b></span>
        </div>
        <div class="sb-rpm">{{ Math.round(vmx?.spindleSpeed ?? 0).toLocaleString() }}<small>rpm</small></div>
        <div :class="`sb-bar ${(vmx?.spindleSpeed ?? 0) / rpmMax < 0.7 ? 'green' : ''}`">
          <i :style="`width:${spindlePct}%`"></i>
        </div>
      </div>

      <!-- Program (current main program name) -->
      <div class="kv2">
        <div class="kv" style="grid-column:1 / -1">
          <div class="l">Program</div>
          <div class="v">{{ vmx?.program || '—' }}</div>
        </div>
      </div>

      <!-- NC state + part count -->
      <div class="kv2">
        <div class="kv">
          <div class="l">NC State</div>
          <div class="v">{{ vmx?.ncAbbr || '—' }}<small style="font-size:10px;color:var(--muted);margin-left:5px">{{ vmx?.ncLabel }}</small></div>
        </div>
        <div class="kv"><div class="l">Part Count</div><div class="v">{{ vmx?.partCount ?? 0 }}</div></div>
      </div>

      <!-- Cumulative timers (native H:MM:SS counters) -->
      <div class="kv2">
        <div class="kv"><div class="l">Cycle Time</div><div class="v">{{ vmx?.cycleTime || '—' }}</div></div>
        <div class="kv"><div class="l">Auto-Op Time</div><div class="v">{{ vmx?.autoOpTime || '—' }}</div></div>
      </div>
      <div class="kv2">
        <div class="kv"><div class="l">Cutting Time</div><div class="v">{{ vmx?.cuttingTime || '—' }}</div></div>
        <div class="kv"><div class="l">Power-On Time</div><div class="v">{{ vmx?.powerOnTime || '—' }}</div></div>
      </div>
    </div>

    <!-- Real VMC1160 — all 13 columns from loggingtable_vmc1160 -->
    <div v-else-if="realVmc1160" class="cnc-right" style="display:flex;flex-direction:column;gap:11px">
      <!-- DRO: X/Y/Z axis positions -->
      <div>
        <div class="blk-t" style="margin-bottom:8px">Axis Position</div>
        <div class="dro">
          <div class="dro-row">
            <span class="dro-ax x">X</span>
            <span class="dro-val">{{ (vmc1160?.posX ?? 0).toFixed(3) }}</span>
            <span class="dro-unit">mm</span>
          </div>
          <div class="dro-row">
            <span class="dro-ax y">Y</span>
            <span class="dro-val">{{ (vmc1160?.posY ?? 0).toFixed(3) }}</span>
            <span class="dro-unit">mm</span>
          </div>
          <div class="dro-row">
            <span class="dro-ax z">Z</span>
            <span class="dro-val">{{ (vmc1160?.posZ ?? 0).toFixed(3) }}</span>
            <span class="dro-unit">mm</span>
          </div>
        </div>
      </div>

      <!-- Spindle (actual) + NC state -->
      <div class="spindle-box">
        <div class="sb-top">
          <span class="sb-l">Spindle (Actual)</span>
          <span class="sb-load">NC <b>{{ vmc1160?.ncAbbr || '—' }}</b></span>
        </div>
        <div class="sb-rpm">{{ Math.round(vmc1160?.spindleSpeed ?? 0).toLocaleString() }}<small>rpm</small></div>
        <div :class="`sb-bar ${(vmc1160?.spindleSpeed ?? 0) / ((props.config.config as any)?.rpmMax ?? 10000) < 0.7 ? 'green' : ''}`">
          <i :style="`width:${vmc1160RpmPct}%`"></i>
        </div>
      </div>

      <!-- Spindle commanded + power -->
      <div class="kv2">
        <div class="kv">
          <div class="l">Spindle (Cmd)</div>
          <div class="v">{{ Math.round(vmc1160?.cmdSpindleSpeed ?? 0).toLocaleString() }}<small style="font-size:10px;color:var(--muted);margin-left:3px">rpm</small></div>
        </div>
        <div class="kv">
          <div class="l">Power</div>
          <div class="v">{{ (vmc1160?.power ?? 0).toFixed(2) }}<small style="font-size:10px;color:var(--muted);margin-left:3px">kW</small></div>
        </div>
      </div>

      <!-- Program + NC state detail -->
      <div class="kv2">
        <div class="kv" style="grid-column:1 / -1">
          <div class="l">Program</div>
          <div class="v">{{ vmc1160?.program || '—' }}</div>
        </div>
      </div>
      <div class="kv2">
        <div class="kv">
          <div class="l">NC State</div>
          <div class="v">{{ vmc1160?.ncAbbr || '—' }}<small style="font-size:10px;color:var(--muted);margin-left:5px">{{ vmc1160?.ncLabel }}</small></div>
        </div>
        <div class="kv">
          <div class="l">Part Count</div>
          <div class="v">{{ vmc1160?.partCount ?? 0 }}</div>
        </div>
      </div>

      <!-- Cumulative time counters (native H:MM:SS) -->
      <div class="kv2">
        <div class="kv"><div class="l">Cycle Time</div><div class="v">{{ vmc1160?.cycleTime || '—' }}</div></div>
        <div class="kv"><div class="l">Auto-Op Time</div><div class="v">{{ vmc1160?.autoOpTime || '—' }}</div></div>
      </div>
      <div class="kv2">
        <div class="kv"><div class="l">Cutting Time</div><div class="v">{{ vmc1160?.cuttingTime || '—' }}</div></div>
        <div class="kv"><div class="l">Power-On Time</div><div class="v">{{ vmc1160?.powerOnTime || '—' }}</div></div>
      </div>
    </div>

    <!-- Generic CNC (mock) — DRO + spindle + program/parts -->
    <div v-else class="cnc-grid">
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

        <!-- Real NC operation-status (Mitsubishi CNCs) -->
        <div class="kv2" v-if="nc">
          <div class="kv" style="grid-column:1 / -1">
            <div class="l">NC State</div>
            <div class="v">{{ nc.code }} — {{ nc.label }}</div>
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

  <!-- Right panel: VMC1160 gets trend charts; other CNCs get OEE -->
  <div class="md-panel" v-if="realVmc1160">
    <div class="md-phead">Power Consumption</div>
    <div class="chart-box" style="flex:0 0 160px">
      <TrendChart :points="powerPoints" color="amber" :showAxes="true" yTitle="kW" yUnit=" kW" />
    </div>
    <div class="md-phead" style="margin-top:18px">Spindle Speed</div>
    <div class="chart-box" style="flex:0 0 160px">
      <TrendChart :points="spindlePoints" color="green" :showAxes="true" yTitle="rpm" yUnit=" rpm" />
    </div>
  </div>

  <!-- Other CNCs: OEE panel -->
  <div v-else class="md-panel">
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
