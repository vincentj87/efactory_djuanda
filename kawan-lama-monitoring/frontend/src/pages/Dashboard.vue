<script setup lang="ts">
import { computed, ref, onMounted } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import FloorPlan from '@/components/FloorPlan.vue'
import OeeDonut from '@/components/OeeDonut.vue'
import ApqBars from '@/components/ApqBars.vue'
import OeeTrendChart from '@/components/OeeTrendChart.vue'
import { useLiveStore } from '@/stores/live'
import { MACHINES } from '@/machines.config'
import { fetchOeeVmx1020History } from '@/lib/api'

const live = useLiveStore()

const focusMachine = computed(() => {
  const fc = MACHINES.find(m => m.focus)
  return fc ? live.machines[fc.slug] : null
})

const running  = computed(() => Object.values(live.machines).filter(m => m.status === 'run').length)
const standby  = computed(() => Object.values(live.machines).filter(m => m.status === 'sb').length)
const offline  = computed(() => Object.values(live.machines).filter(m => m.status === 'off').length)
const avgUt    = computed(() => {
  // Normalise utilisation to a 0–1 fraction: some feeds send 0–1, others 0–100.
  const vals = Object.values(live.machines).map(m => {
    const u = m.ut ?? 0
    return u > 1 ? u / 100 : u
  })
  return vals.length ? (vals.reduce((a, b) => a + b, 0) / vals.length) : 0
})

// OEE history = per-day A/P/Q/OEE from the native public.oee_vmx1020 table
// (/api/oee/vmx1020/history). The day picker below selects which day to show;
// the donut, A/P/Q bars and trend all reflect the chosen day's averages.
interface OeeHist {
  dates: string[]
  selected: string | null
  summary: { A: number; P: number; Q: number; oee: number } | null
  latest: { A: number; P: number; Q: number; oee: number } | null
  trend: { ts: string; value: number; A?: number; P?: number; Q?: number }[]
}
const oeeHist = ref<OeeHist>({ dates: [], selected: null, summary: null, latest: null, trend: [] })
const selectedDate = ref('')

async function loadOeeHist() {
  try {
    const r = await fetchOeeVmx1020History(selectedDate.value)
    oeeHist.value = r
    if (!selectedDate.value) selectedDate.value = r.selected ?? ''
  } catch {}
}

// The newest day with data is treated as "today" — only then are the live OK/NG
// part counts meaningful (the native OEE table stores ratios, not part counts).
const isLatestDay = computed(() =>
  !oeeHist.value.dates.length || selectedDate.value === oeeHist.value.dates[0])

// Use latest (most recent computed row) for the live OEE donut + A/P/Q bars so
// the floor-map shows the same value as the machines page. Fall back to the
// day summary only when no latest row is available (e.g. empty table).
const oee = computed(() => oeeHist.value.latest ?? oeeHist.value.summary ?? { A: 0, P: 0, Q: 0, oee: 0 })
const oeePct = computed(() => oeeHist.value.latest?.oee ?? oeeHist.value.summary?.oee ?? 0)
const oeeTrend = computed(() => oeeHist.value.trend)

function dayLabel(iso: string) {
  if (iso === oeeHist.value.dates[0]) return 'Today'
  return new Date(iso + 'T00:00:00').toLocaleDateString(undefined, {
    weekday: 'short', day: '2-digit', month: 'short',
  })
}

onMounted(() => {
  loadOeeHist()
  // Refresh ~1/min so the latest (today) day keeps tracking the live compute.
  setInterval(() => { if (isLatestDay.value) loadOeeHist() }, 60_000)
})

// OK/NG/Yield come from efactory.production_counts (snapshot.counts, one
// normalized stream for every machine kind); live telemetry good/total is
// only a fallback while the first counts row is in flight.
const okCount = computed(() => {
  const c = focusMachine.value?.counts
  if (c) return c.ok
  const m = focusMachine.value?.metrics as any
  return m?.good ?? 0
})
const ngCount = computed(() => {
  const c = focusMachine.value?.counts
  if (c) return c.ng
  const m = focusMachine.value?.metrics as any
  if (!m || m.total == null || m.good == null) return 0
  return Math.max(0, m.total - m.good)
})
// Yield = live OK/(OK+NG) for the latest day; for historical days the native
// table only keeps the quality ratio, so fall back to that day's avg Quality.
const yieldPct = computed(() => {
  if (isLatestDay.value) {
    const tot = okCount.value + ngCount.value
    return tot ? ((okCount.value / tot) * 100).toFixed(1) : '—'
  }
  const q = oeeHist.value.latest?.Q ?? oeeHist.value.summary?.Q
  return q != null ? (q * 100).toFixed(1) : '—'
})
</script>

<template>
  <PageHeader title="Smart <b>e-Factory</b>" subtitle="Kawan Lama Solution · Live Floor Monitor" />

  <div id="content">
    <!-- Left: Floor Plan -->
    <div class="panel">
      <div class="p-head">
        <div class="p-tt">
          <span class="t">Floor Plan</span>
          <span class="s">Showroom Atas · Real-time</span>
        </div>
        <div class="p-tools">
          <span class="p-chip"><span class="ch-dot run"></span>Running <span class="num" style="margin-left:6px">{{ running }}</span></span>
          <span class="p-chip"><span class="ch-dot sb"></span>Standby <span class="num" style="margin-left:6px">{{ standby }}</span></span>
          <span class="p-chip"><span class="ch-dot off"></span>Offline <span class="num" style="margin-left:6px">{{ offline }}</span></span>
          <span class="p-chip">Avg Util <span class="num" style="margin-left:6px">{{ (avgUt * 100).toFixed(0) }}%</span></span>
        </div>
      </div>
      <div class="p-body">
        <FloorPlan />
      </div>
    </div>

    <!-- Right: OEE Panel (real VMX1020 compute, bridged onto the focus machine) -->
    <div class="panel">
      <div class="p-head">
        <div class="p-tt">
          <span class="t">OEE — Feeler VMX1020</span>
          <span class="s">{{ isLatestDay ? 'Live · Shift 1 &amp; 2' : 'History · Shift 1 &amp; 2' }}</span>
        </div>
        <div class="p-tools">
          <label class="day-pick">
            <span class="dp-cap">Day</span>
            <select v-model="selectedDate" @change="loadOeeHist">
              <option v-for="d in oeeHist.dates" :key="d" :value="d">{{ dayLabel(d) }}</option>
            </select>
          </label>
        </div>
      </div>
      <div class="p-body">
        <div class="oee-stack">
          <div class="os-top">
            <OeeDonut :value="oeePct" label="OEE" :size="150" />
            <ApqBars :a="oee.A" :p="oee.P" :q="oee.Q" />
          </div>

          <div class="os-trend">
            <div class="blk-t">OEE Trend — Today (A · P · Q)</div>
            <div class="chart-box">
              <OeeTrendChart :points="oeeTrend" />
            </div>
          </div>

          <div>
            <div class="blk-t">Quality Inspection</div>
            <div class="okng">
              <div class="cell">
                <div class="c-t"><span class="dotok"></span>OK Parts</div>
                <div class="c-v">{{ isLatestDay ? okCount : '—' }}<small> pcs</small></div>
              </div>
              <div class="cell">
                <div class="c-t"><span class="dotng"></span>NG Parts</div>
                <div class="c-v">{{ isLatestDay ? ngCount : '—' }}<small> pcs</small></div>
              </div>
              <div class="cell">
                <div class="c-t">Yield</div>
                <div class="c-v">{{ yieldPct }}<small> %</small></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>

  <footer>
    <span>Kawan Lama Solution</span><span class="dot-sep"></span>
    <span>Smart e-Factory Exhibition</span><span class="dot-sep"></span>
    <span>Expo Juanda 2026</span>
    <span class="ft-r">
      Machines <span class="num" style="margin-left:6px">{{ Object.keys(live.machines).length }}</span>
    </span>
  </footer>
</template>

<style scoped>
#content { grid-template-columns: 1.5fr 1fr; grid-template-rows: 1fr; }
.ch-dot { width: 7px; height: 7px; border-radius: 50%; flex: 0 0 auto; }
.ch-dot.run { background: var(--green); box-shadow: 0 0 0 2px var(--green-soft); }
.ch-dot.sb  { background: var(--amber); box-shadow: 0 0 0 2px var(--amber-soft); }
.ch-dot.off { background: var(--off);   box-shadow: 0 0 0 2px var(--off-soft); }

/* Per-day OEE history picker (floor OEE panel head). */
.day-pick { display: inline-flex; align-items: center; gap: 8px; }
.dp-cap { font-size: 11px; color: var(--muted); font-weight: 600; letter-spacing: .02em; }
.day-pick select {
  appearance: none;
  background: var(--glass-2);
  border: 1px solid var(--glass-border);
  color: var(--ink);
  font: inherit;
  font-size: 12px;
  font-weight: 600;
  padding: 5px 26px 5px 10px;
  border-radius: 8px;
  cursor: pointer;
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'><path d='M1 1l4 4 4-4' fill='none' stroke='%23888' stroke-width='1.5' stroke-linecap='round'/></svg>");
  background-repeat: no-repeat;
  background-position: right 10px center;
}
.day-pick select:hover { background-color: var(--hover); }
.day-pick select:focus { outline: none; border-color: var(--green); }
.day-pick option { color: initial; }
</style>
