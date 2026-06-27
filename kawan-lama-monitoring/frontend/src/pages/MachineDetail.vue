<script setup lang="ts">
import { computed, watchEffect } from 'vue'
import { useRoute } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import StatusTimeline from '@/components/StatusTimeline.vue'
import CncDetail from '@/components/detail/CncDetail.vue'
import CmmDetail from '@/components/detail/CmmDetail.vue'
import RobotDetail from '@/components/detail/RobotDetail.vue'
import EdmDetail from '@/components/detail/EdmDetail.vue'
import PressDetail from '@/components/detail/PressDetail.vue'
import PackDetail from '@/components/detail/PackDetail.vue'
import AmrDetail from '@/components/detail/AmrDetail.vue'
import { useLiveStore } from '@/stores/live'
import { MACHINES } from '@/machines.config'
import { fmtRh, fmtNum } from '@/lib/format'
import type { CmmMetrics } from '@/lib/types'

const route = useRoute()
const live  = useLiveStore()

const slug   = computed(() => route.params.slug as string)
const config = computed(() => MACHINES.find(m => m.slug === slug.value))
const snap   = computed(() => live.machines[slug.value])
const status = computed(() => snap.value?.status ?? 'off')
// Real NC operation-status (Mitsubishi CNCs): drives the badge text/label;
// the colour still comes from `status`. Absent for every other machine.
const nc     = computed(() => snap.value?.nc)
const cmmM   = computed(() =>
  config.value?.kind === 'cmm' ? (snap.value?.metrics as Partial<CmmMetrics> | undefined) : undefined)

watchEffect(() => {
  const el = document.getElementById('stage')
  if (el) el.dataset.mstatus = status.value
})

const statusLabel: Record<string, string> = { run: 'Running', sb: 'Standby', off: 'Offline' }

const ICONS: Record<string, string> = {
  cnc:   `<svg width="38" height="38" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4"><path d="M9 3H5a2 2 0 0 0-2 2v4m6-6h10a2 2 0 0 1 2 2v4M9 3v18m0 0h10a2 2 0 0 0 2-2v-4M9 21H5a2 2 0 0 1-2-2v-4m0 0h18"/></svg>`,
  cmm:   `<svg width="38" height="38" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4"><circle cx="12" cy="12" r="3"/><path d="M12 2v4m0 12v4M2 12h4m12 0h4"/></svg>`,
  robot: `<svg width="38" height="38" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4"><rect x="8" y="11" width="8" height="8" rx="1"/><path d="M12 11V7m-2 0h4m-5 4v-1a3 3 0 0 1 6 0v1"/><circle cx="9.5" cy="15.5" r=".6" fill="currentColor"/><circle cx="14.5" cy="15.5" r=".6" fill="currentColor"/></svg>`,
  press: `<svg width="38" height="38" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4"><path d="M4 9h16v5H4zM4 14h16v2H4zM12 4v5M9 4h6"/></svg>`,
  pack:  `<svg width="38" height="38" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/></svg>`,
  amr:   `<svg width="38" height="38" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4"><rect x="3" y="12" width="18" height="8" rx="2"/><path d="M7 12V8a5 5 0 0 1 10 0v4"/><circle cx="12" cy="16" r="1" fill="currentColor"/></svg>`,
}

const detailComp = computed(() => {
  const k = config.value?.kind
  // The MV1200S wire-EDM is a robot-kind floor node but reports EDM metrics —
  // render the dedicated EDM panel when the live snapshot carries them.
  if (k === 'robot' && (snap.value?.metrics as { edm?: boolean } | undefined)?.edm)
    return EdmDetail
  return k === 'cnc' ? CncDetail
    : k === 'cmm'   ? CmmDetail
    : k === 'robot' ? RobotDetail
    : k === 'press' ? PressDetail
    : k === 'pack'  ? PackDetail
    : k === 'amr'   ? AmrDetail
    : null
})
</script>

<template>
  <PageHeader :title="config?.name ?? slug" :subtitle="config?.type">
    <template #left>
      <RouterLink to="/" class="md-back" style="margin-top:4px">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="15 18 9 12 15 6"/></svg>
        Back to Floor
      </RouterLink>
    </template>
  </PageHeader>

  <div id="content" v-if="config">
    <!-- Hero row -->
    <div class="md-hero">
      <div class="md-icon" v-html="ICONS[config.kind]"></div>
      <div class="md-id">
        <div class="md-name">{{ config.name }}</div>
        <div class="md-sub">
          <span class="md-type">{{ config.type }}</span>
          <span class="md-zone">{{ config.zone }}</span>
        </div>
      </div>
      <span :class="`md-badge ${status}`">
        <span class="bd"></span>{{ nc ? `${nc.code} · ${statusLabel[status]}` : statusLabel[status] }}
      </span>
      <span v-if="nc" class="md-nc-label">{{ nc.label }}</span>
      <!-- The CMM's MTConnect agent publishes no runtime/utilization/power —
           surface the live values it does have instead. -->
      <div class="md-tiles" v-if="config.kind === 'cmm'">
        <div class="md-tile">
          <span class="l">Part Temp</span>
          <span class="v">{{ cmmM?.temp != null ? cmmM.temp.toFixed(2) : '—' }}<small>°C</small></span>
        </div>
        <div class="md-tile">
          <span class="l">Characteristics</span>
          <span class="v">{{ cmmM ? `${cmmM.charGood ?? 0}/${cmmM.charAll ?? 0}` : '—' }}</span>
        </div>
        <div class="md-tile">
          <span class="l">Pass Rate</span>
          <span class="v">{{ cmmM?.passRate != null && (cmmM.charAll ?? 0) > 0 ? cmmM.passRate.toFixed(1) : '—' }}<small>%</small></span>
        </div>
      </div>
      <div class="md-tiles" v-else>
        <div class="md-tile">
          <span class="l">Runtime Today</span>
          <span class="v">{{ snap ? fmtRh(snap.rh) : '—' }}</span>
        </div>
        <div class="md-tile">
          <span class="l">Utilization</span>
          <span class="v">{{ snap ? (snap.ut * 100).toFixed(0) : '—' }}<small>%</small></span>
        </div>
        <div class="md-tile">
          <span class="l">Power</span>
          <span class="v">{{ snap ? fmtNum(snap.kw, 1) : '—' }}<small>kW</small></span>
        </div>
      </div>
    </div>

    <!-- Detail body -->
    <div class="md-body" v-if="snap">
      <component :is="detailComp" :snap="snap" :config="config" />
    </div>
    <div class="md-body" v-else>
      <div class="md-panel" style="align-items:center;justify-content:center;color:var(--muted)">
        Waiting for live data…
      </div>
    </div>
  </div>

  <div id="content" v-else style="display:flex;align-items:center;justify-content:center;color:var(--muted)">
    Machine "{{ slug }}" not found.
  </div>

  <footer>
    <span>{{ config?.vendor ?? '—' }}</span><span class="dot-sep"></span>
    <span>{{ config?.type }}</span>
    <span class="ft-r">
      Zone <span class="num" style="margin-left:6px">{{ config?.zone }}</span>
    </span>
  </footer>
</template>

<style scoped>
#content { grid-template-columns: 1fr; grid-template-rows: auto 1fr; gap: 14px; }
.md-nc-label { margin-left: 10px; font-size: 12px; color: var(--muted); align-self: center; white-space: nowrap; }
</style>
