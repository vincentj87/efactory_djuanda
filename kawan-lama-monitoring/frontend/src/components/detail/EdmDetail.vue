<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import type { MachineSnapshot, EdmMetrics } from '@/lib/types'
import type { MachineConfig } from '@/machines.config'
import StatusTimeline from '@/components/StatusTimeline.vue'
import { fetchMv1200sLive } from '@/lib/api'

const props = defineProps<{ snap: MachineSnapshot; config: MachineConfig }>()
const m = computed(() => (props.snap.metrics ?? {}) as Partial<EdmMetrics>)

// Live axis positions (X, Y, Z, U, V) — only show axes the machine reports.
const axes = computed(() => {
  const a = m.value.axes ?? {}
  return (['X', 'Y', 'Z', 'U', 'V'] as const)
    .filter(k => a[k] != null)
    .map(k => ({ name: k, val: (a[k] as number).toFixed(4) }))
})

const dash = (v: unknown) => (v === '' || v == null ? '—' : String(v))
const fmt = (v: number | undefined, unit: string, dec = 2) =>
  v != null && v !== 0 ? `${v.toFixed(dec)} ${unit}` : '—'

// ── Real MV1200S: live data polled from public.loggingtable_mv1200s ──────────
interface Mv1200sLive {
  available: boolean
  job: string; material: string; taper: string; machiningTime: string
  plateThk: number; wireDia: number; wireOffset: number; roughness: number
  wireMode: string; sparkMode: string; workCoord: string
  posX: number; posY: number; posZ: number; posU: number; posV: number
  progHeader: string; mcodes: string[]
  updatedAt: string | null
}
const realEdm = computed(() => (props.config.config as any)?.realLogging === 'mv1200s')
const dbLive = ref<Mv1200sLive | null>(null)

// Prefer DB row; fall back to WS snapshot metrics so the panel is never blank.
const live = computed(() => {
  if (dbLive.value) return dbLive.value
  const mm = m.value
  if (!mm.job && !mm.material) return null
  return {
    available: true,
    job: mm.job ?? '', material: mm.material ?? '',
    taper: mm.taper ?? '', machiningTime: mm.machiningTime ?? '',
    plateThk: mm.plateThk ?? 0, wireDia: mm.wireDia ?? 0,
    wireOffset: mm.wireOffset ?? 0, roughness: mm.roughness ?? 0,
    wireMode: mm.wireMode ?? '', sparkMode: mm.sparkMode ?? '',
    workCoord: mm.workCoord ?? '',
    posX: mm.axes?.X ?? 0, posY: mm.axes?.Y ?? 0, posZ: mm.axes?.Z ?? 0,
    posU: mm.axes?.U ?? 0, posV: mm.axes?.V ?? 0,
    progHeader: mm.prog ?? '',
    mcodes: (mm.progLines ?? []).slice(1),
    updatedAt: null,
  } as Mv1200sLive
})

const liveAxes = computed(() => {
  if (!live.value) return []
  const l = live.value
  return [
    { name: 'X', val: l.posX.toFixed(4) },
    { name: 'Y', val: l.posY.toFixed(4) },
    { name: 'Z', val: l.posZ.toFixed(4) },
    ...(l.posU !== 0 ? [{ name: 'U', val: l.posU.toFixed(4) }] : []),
    ...(l.posV !== 0 ? [{ name: 'V', val: l.posV.toFixed(4) }] : []),
  ]
})

let timer: ReturnType<typeof setInterval> | null = null
async function poll() {
  try { dbLive.value = await fetchMv1200sLive() } catch { /* keep last */ }
}
onMounted(() => {
  if (!realEdm.value) return
  poll()
  timer = setInterval(poll, 2000)
})
onUnmounted(() => { if (timer) clearInterval(timer) })
</script>

<template>
  <!-- Primary: active machining job + all EDM parameters -->
  <div class="md-panel">
    <div class="md-phead">Machining</div>

    <!-- Job header card -->
    <div class="edm-job">
      <div class="f">{{ dash(live?.job ?? m.job) }}</div>
      <div class="s">{{ dash(live?.material ?? m.material) }} · {{ dash(live?.progHeader ?? m.prog) }}</div>
    </div>

    <!-- Machining parameters: 2-column grid -->
    <div class="kv2" style="margin-bottom:14px">
      <div class="kv">
        <div class="l">Job / Part</div>
        <div class="v">{{ dash(live?.job ?? m.job) }}</div>
      </div>
      <div class="kv">
        <div class="l">Material</div>
        <div class="v">{{ dash(live?.material ?? m.material) }}</div>
      </div>
      <div class="kv">
        <div class="l">Work Coordinate</div>
        <div class="v">{{ dash(live?.workCoord ?? m.workCoord) }}</div>
      </div>
      <div class="kv">
        <div class="l">Taper Mode</div>
        <div class="v">{{ dash(live?.taper ?? m.taper) }}</div>
      </div>
      <div class="kv">
        <div class="l">Wire Ø</div>
        <div class="v">{{ fmt(live?.wireDia ?? m.wireDia, 'mm', 3) }}</div>
      </div>
      <div class="kv">
        <div class="l">Wire Offset</div>
        <div class="v">{{ fmt(live?.wireOffset ?? m.wireOffset, 'mm', 4) }}</div>
      </div>
      <div class="kv">
        <div class="l">Plate Thickness</div>
        <div class="v">{{ fmt(live?.plateThk ?? m.plateThk, 'mm', 1) }}</div>
      </div>
      <div class="kv">
        <div class="l">Surface Roughness</div>
        <div class="v">{{ fmt(live?.roughness ?? m.roughness, 'Rz', 1) }}</div>
      </div>
      <div class="kv">
        <div class="l">Wire Direction</div>
        <div class="v">{{ dash(live?.wireMode ?? m.wireMode) }}</div>
      </div>
      <div class="kv">
        <div class="l">Spark Mode</div>
        <div class="v">{{ dash(live?.sparkMode ?? m.sparkMode) }}</div>
      </div>
    </div>

    <!-- Active program header + M-codes -->
    <template v-if="(live?.progHeader ?? m.prog)">
      <div class="blk-t" style="margin-bottom:8px">Active Program</div>
      <div class="edm-codes">
        <span class="edm-code edm-pass">{{ live?.progHeader ?? m.prog }}</span>
        <span
          class="edm-code"
          v-for="(c, i) in (live?.mcodes ?? (m.progLines ?? []).slice(1))"
          :key="i"
        >{{ c }}</span>
      </div>
    </template>

    <StatusTimeline :machineSlug="snap.slug" :rh="snap.rh" />
  </div>

  <!-- Secondary: machine status + live axis positions -->
  <div class="md-panel">
    <div class="md-phead">Status & Position</div>

    <!-- Machining time — prominent tile at top -->
    <div class="kv" style="margin-bottom:14px">
      <div class="l">Machining Time</div>
      <div class="v">{{ dash(live?.machiningTime ?? m.machiningTime) }}</div>
    </div>

    <!-- Availability badge -->
    <div class="avail-row" style="margin-bottom:14px">
      <span :class="['avail-dot', (live?.available ?? true) ? 'run' : 'off']"></span>
      <span class="avail-lbl">{{ (live?.available ?? true) ? 'Machine Available' : 'Unavailable / Off' }}</span>
    </div>

    <div class="blk-t" style="margin-bottom:10px">Live Position</div>
    <div class="axes" v-if="realEdm ? liveAxes.length : axes.length">
      <div class="axis" v-for="a in (realEdm ? liveAxes : axes)" :key="a.name">
        <span class="an">{{ a.name }}</span>
        <span class="av">{{ a.val }}<small>mm</small></span>
      </div>
    </div>
    <div v-else class="edm-empty">No position data — machine offline.</div>

    <!-- Update timestamp -->
    <div v-if="live?.updatedAt" class="upd-ts">
      Updated {{ new Date(live.updatedAt).toLocaleTimeString() }}
    </div>
  </div>
</template>

<style scoped>
.edm-job {
  display: flex; flex-direction: column; gap: 3px;
  padding: 12px 14px; margin-bottom: 14px;
  border: 1px solid var(--line); border-radius: 11px; background: var(--inset);
}
.edm-job .f { font-size: 18px; font-weight: 700; color: var(--text); }
.edm-job .s { font-size: 12px; color: var(--muted); }
.edm-codes { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 14px; }
.edm-code {
  font-family: var(--mono); font-size: 12px; padding: 3px 9px;
  border: 1px solid var(--line); border-radius: 7px; background: var(--inset); color: var(--text);
}
.edm-pass { border-color: var(--green); color: var(--green); font-weight: 600; }
.avail-row { display: flex; align-items: center; gap: 8px; margin-top: 14px; }
.avail-dot { width: 8px; height: 8px; border-radius: 50%; flex: 0 0 auto; }
.avail-dot.run { background: var(--green); box-shadow: 0 0 0 2px var(--green-soft); }
.avail-dot.off { background: var(--off);   box-shadow: 0 0 0 2px var(--off-soft); }
.avail-lbl { font-size: 12px; color: var(--muted); font-weight: 600; }
.axes { display: grid; grid-template-columns: repeat(auto-fit, minmax(96px, 1fr)); gap: 9px; }
.axis {
  display: flex; flex-direction: column; gap: 4px; padding: 11px 13px;
  border: 1px solid var(--line); border-radius: 11px; background: var(--inset);
}
.axis .an { font-size: 11px; font-weight: 700; letter-spacing: .08em; color: var(--muted); }
.axis .av { font-family: var(--mono); font-size: 18px; font-weight: 600; color: var(--text); }
.axis .av small { font-size: 10px; color: var(--muted); margin-left: 3px; }
.edm-empty { color: var(--muted); font-size: 13px; padding: 10px 0; }
.upd-ts { font-size: 10px; color: var(--muted); margin-top: 12px; text-align: right; }
</style>
