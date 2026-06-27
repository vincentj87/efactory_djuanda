<script setup lang="ts">
import { computed } from 'vue'
import type { MachineSnapshot, CmmMetrics } from '@/lib/types'
import type { MachineConfig } from '@/machines.config'
import StatusTimeline from '@/components/StatusTimeline.vue'
import CmmTempTrend from '@/components/detail/CmmTempTrend.vue'

const props = defineProps<{ snap: MachineSnapshot; config: MachineConfig }>()
const m = computed(() => (props.snap.metrics ?? {}) as Partial<CmmMetrics>)

const charAll  = computed(() => m.value.charAll ?? 0)
const charGood = computed(() => m.value.charGood ?? 0)
const charBad  = computed(() => m.value.charBad ?? 0)

// Verdict for the current part: only meaningful once characteristics exist.
const verdict = computed<'pass' | 'fail' | 'idle'>(() =>
  charAll.value === 0 ? 'idle' : charBad.value > 0 ? 'fail' : 'pass')
const verdictLabel = computed(() =>
  verdict.value === 'idle' ? (m.value.exec || 'IDLE') : verdict.value === 'pass' ? 'PASS' : 'FAIL')

const goodPct = computed(() =>
  charAll.value > 0 ? (charGood.value / charAll.value) * 100 : 0)

const hasError = computed(() =>
  !!m.value.errorText || (m.value.condition && m.value.condition !== 'Normal'))

// Part temperature is barely-changing (a temperature-controlled lab), and 0/blank
// means the agent reported UNAVAILABLE — show "—" then, not a fake "0.000 °C".
const tempC = computed(() => {
  const v = Number(m.value.temp)
  return Number.isFinite(v) && v > 0 ? v.toFixed(3) + ' °C' : '—'
})

const fmtRep = (n?: number | null) => (n == null ? '—' : String(n))
</script>

<template>
  <!-- Primary: live measurement session (MTConnect /current) -->
  <div class="md-panel">
    <div class="md-phead">Measurement Session</div>

    <div class="cmm-result">
      <span :class="`cmm-badge ${verdict === 'fail' ? 'fail' : verdict === 'pass' ? 'pass' : 'idle'}`">
        {{ verdictLabel }}
      </span>
      <div class="cmm-meta">
        <div class="f">{{ m.part ?? '—' }}</div>
        <div class="s">
          Serial {{ m.serial || '—' }} · Program {{ m.prog ?? '—' }}
        </div>
      </div>
    </div>

    <div v-if="hasError" class="cmm-error">
      <strong>{{ m.condition && m.condition !== 'Normal' ? m.condition : 'Error' }}:</strong>
      {{ m.errorText || 'motion program condition reported' }}
    </div>

    <div class="kv2" style="margin-bottom:11px">
      <div class="kv"><div class="l">Execution</div><div class="v">{{ m.exec || '—' }}</div></div>
      <div class="kv"><div class="l">Controller Mode</div><div class="v">{{ m.mode || '—' }}</div></div>
      <div class="kv"><div class="l">Functional Mode</div><div class="v">{{ m.funcMode || '—' }}</div></div>
      <div class="kv"><div class="l">Part Temperature</div><div class="v">{{ tempC }}</div></div>
      <div class="kv"><div class="l">Planned Repetition</div><div class="v">{{ fmtRep(m.plannedRep) }}</div></div>
      <div class="kv"><div class="l">Remaining Repetition</div><div class="v">{{ fmtRep(m.remainingRep) }}</div></div>
    </div>

    <div class="temp-head">
      <span class="temp-title">Part Temperature · Last Hour</span>
      <span class="temp-now">{{ tempC }}</span>
    </div>
    <CmmTempTrend :slug="snap.slug" />

    <StatusTimeline :machineSlug="snap.slug" :rh="snap.rh" />
  </div>

  <!-- Secondary: characteristic counts for the current part -->
  <div class="md-panel">
    <div class="md-phead">Characteristics · Current Part</div>

    <div class="big-stat" :style="`border-color:${verdict === 'fail' ? 'var(--off-soft)' : 'var(--green-soft)'}`">
      <div class="bs-v" :style="`color:${verdict === 'fail' ? 'var(--off)' : 'var(--green)'}`">
        {{ charAll > 0 ? (m.passRate ?? 0).toFixed(1) + '%' : '—' }}
      </div>
      <div class="bs-l">In Tolerance</div>
    </div>

    <div class="cmm-bar" v-if="charAll > 0">
      <div class="cmm-bar-fill" :style="`width:${goodPct}%`"></div>
    </div>

    <div class="kv2">
      <div class="kv"><div class="l">Measured</div><div class="v">{{ charAll }}</div></div>
      <div class="kv"><div class="l">In Tolerance</div><div class="v" style="color:var(--green)">{{ charGood }}</div></div>
      <div class="kv"><div class="l">Out of Tolerance</div><div class="v" :style="charBad > 0 ? 'color:var(--off)' : ''">{{ charBad }}</div></div>
      <div class="kv"><div class="l">Condition</div><div class="v">{{ m.condition || '—' }}</div></div>
    </div>
  </div>
</template>

<style scoped>
.cmm-badge.idle { background: var(--inset); color: var(--muted); border: 1px solid var(--line); font-size: 18px; }
.cmm-error {
  border: 1px solid var(--off-soft); background: var(--off-soft); color: var(--off-text);
  border-radius: 11px; padding: 11px 14px; font-size: 13px; margin-bottom: 14px;
}
.cmm-bar {
  height: 8px; border-radius: 4px; background: var(--off-soft);
  overflow: hidden; margin-bottom: 14px;
}
.cmm-bar-fill { height: 100%; background: var(--green); border-radius: 4px; transition: width .4s ease; }
.temp-head { display: flex; align-items: baseline; justify-content: space-between; margin-bottom: 4px; }
.temp-title { font-size: 11px; letter-spacing: .06em; text-transform: uppercase; color: var(--muted); font-weight: 600; }
.temp-now { font-family: var(--mono); font-weight: 600; font-size: 14px; color: var(--text); }
</style>
