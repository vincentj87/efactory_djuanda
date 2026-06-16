<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import TrendChart from '@/components/TrendChart.vue'
import BarChart from '@/components/BarChart.vue'
import { ENERGY_AREAS } from '@/machines.config'

interface AreaBar { name: string; value: number }
interface AreaData { name: string; kwh: number; kw: number; bars?: AreaBar[] }
interface EnergyData {
  today: number; month: number; peak: number; peakArea: string; co2: number
  areas: AreaData[]
  trend: { ts: string; kwh: number }[]
}

const data = ref<EnergyData | null>(null)
const loading = ref(true)

async function load() {
  try {
    const today = new Date().toISOString().slice(0, 10)
    const res = await fetch(`/api/energy?date=${today}`)
    if (res.ok) data.value = await res.json()
  } catch {}
  finally { loading.value = false }
}

onMounted(load)

setInterval(load, 60_000)

const todayKwh = computed(() => data.value?.today ?? 0)
const monthKwh = computed(() => data.value?.month ?? 0)
const peakKw   = computed(() => data.value?.peak ?? 0)
const peakArea = computed(() => data.value?.peakArea ?? '')
const co2      = computed(() => data.value?.co2 ?? 0)
// Areas come straight from efactory.energy_readings; with no data we still show
// the three named cards (zeroed) rather than fabricated consumption figures.
const areas    = computed<AreaData[]>(() =>
  data.value?.areas ?? ENERGY_AREAS.map(name => ({ name, kwh: 0, kw: 0, bars: [] })),
)
// Hourly facility trend from the DB (kWh per hour). Empty → chart shows "No data".
const trendPts = computed(() =>
  (data.value?.trend ?? []).map(t => ({ ts: t.ts, value: t.kwh })),
)

const areaColor = ['r', 'b', 'n']
const areaHeaderClass = ['r', 'b', 'n']

// Always kWh (no MWh switch); large numbers get thousands separators.
function fmt1(v: number)   { return v.toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) }
function fmtInt(v: number) { return v.toLocaleString('en-US', { maximumFractionDigits: 0 }) }
</script>

<template>
  <PageHeader title="Energy <b>Consumption</b>" subtitle="Live power usage · Indonesia grid · CO₂ factor 0.82 kg/kWh" />

  <div id="content">
    <!-- KPI row -->
    <div class="e-top">
      <div class="e-kpi">
        <div class="kt">
          <span class="kic r">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
          </span>
          <span class="kl">Energy Today</span>
        </div>
        <div class="kv">{{ fmt1(todayKwh) }}<small>kWh</small></div>
        <div class="kd">Facility total · ≈ <b>{{ fmtInt(co2) }}</b> kg CO₂</div>
      </div>
      <div class="e-kpi">
        <div class="kt">
          <span class="kic b">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M9 21V9"/></svg>
          </span>
          <span class="kl">This Month</span>
        </div>
        <div class="kv">{{ fmtInt(monthKwh) }}<small>kWh</small></div>
        <div class="kd">Cumulative month-to-date</div>
      </div>
      <div class="e-kpi">
        <div class="kt">
          <span class="kic a">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
          </span>
          <span class="kl">Peak Demand</span>
        </div>
        <div class="kv">{{ fmt1(peakKw) }}<small>kW</small></div>
        <div class="kd">Highest area draw · <b>{{ peakArea || '—' }}</b></div>
      </div>
    </div>

    <!-- Bottom: trend + areas -->
    <div class="panel">
      <div class="p-head">
        <div class="p-tt">
          <span class="t">Power Trend · Today</span>
          <span class="s">Facility total kWh per hour</span>
        </div>
      </div>
      <div class="p-body" style="flex-direction:column;gap:14px">
        <div class="etrend-box" style="flex:0 0 200px">
          <TrendChart
            :points="trendPts"
            color="var(--steel)"
            show-axes
            time-axis
            x-title="Hour"
            y-title="kWh / h"
            y-unit=" kWh"
          />
        </div>
        <div class="area-t">Area Breakdown</div>
        <div class="areas">
          <div class="area" v-for="(area, i) in areas" :key="area.name">
            <div :class="`a-h ${areaHeaderClass[i]}`">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
              {{ area.name }}
            </div>
            <div class="a-b">
              <div class="a-now">
                <span class="v">{{ fmt1(area.kw) }}</span>
                <span class="u">kW peak</span>
              </div>
              <div class="a-month">Today: <b>{{ fmt1(area.kwh) }} kWh</b></div>
              <div class="a-chart">
                <BarChart
                  :bars="area.bars ?? []"
                  :color="i===0?'var(--red)':i===1?'var(--steel)':'var(--muted)'"
                />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>

  <footer>
    <span>Kawan Lama Solution</span><span class="dot-sep"></span>
    <span>Energy Monitoring</span><span class="dot-sep"></span>
    <span>Auto-refresh every 60 s</span>
  </footer>
</template>

<style scoped>
#content { grid-template-columns: 1fr; grid-template-rows: auto 1fr; }
</style>
