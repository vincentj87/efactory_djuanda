<script setup lang="ts">
import { computed, ref, onMounted } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import FloorPlan from '@/components/FloorPlan.vue'
import OeeDonut from '@/components/OeeDonut.vue'
import ApqBars from '@/components/ApqBars.vue'
import OeeTrendChart from '@/components/OeeTrendChart.vue'
import { useLiveStore } from '@/stores/live'
import { MACHINES } from '@/machines.config'
import { fetchOee } from '@/lib/api'

const live = useLiveStore()

const focusMachine = computed(() => {
  const fc = MACHINES.find(m => m.focus)
  return fc ? live.machines[fc.slug] : null
})

const oee = computed(() => focusMachine.value?.oee ?? { A: 0, P: 0, Q: 0 })
const oeePct = computed(() => oee.value.A * oee.value.P * oee.value.Q * 100)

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

// OEE trend = today's hourly OEE + A/P/Q from efactory.oee_intervals (/api/oee/{slug}).
const focusSlug = MACHINES.find(m => m.focus)?.slug ?? ''
const oeeTrend = ref<{ ts: string; value: number; A?: number; P?: number; Q?: number }[]>([])
async function loadOeeTrend() {
  if (!focusSlug) return
  try { oeeTrend.value = (await fetchOee(focusSlug)).trend ?? [] } catch {}
}
onMounted(() => {
  loadOeeTrend()
  setInterval(loadOeeTrend, 60_000)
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

    <!-- Right: OEE Panel (GUT Feeler focus machine) -->
    <div class="panel">
      <div class="p-head">
        <div class="p-tt">
          <span class="t">OEE — GUT Feeler GV-403</span>
          <span class="s">Today · Shift 1 &amp; 2</span>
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
                <div class="c-v">{{ okCount }}<small> pcs</small></div>
              </div>
              <div class="cell">
                <div class="c-t"><span class="dotng"></span>NG Parts</div>
                <div class="c-v">{{ ngCount }}<small> pcs</small></div>
              </div>
              <div class="cell">
                <div class="c-t">Yield</div>
                <div class="c-v">{{ okCount + ngCount ? ((okCount / (okCount + ngCount)) * 100).toFixed(1) : '—' }}<small> %</small></div>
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
</style>
