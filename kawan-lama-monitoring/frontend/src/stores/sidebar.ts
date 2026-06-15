import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import { sendSettings } from '@/lib/ws'

const KEY = 'kl_sidebar_v1'

// localStorage is only a fast-paint cache; the server owns the shared sidebar
// state and pushes it over the WebSocket on connect. See stores/theme.ts.
function load(): { collapsed: boolean; auto: boolean } {
  try { return { collapsed: false, auto: false, ...JSON.parse(localStorage.getItem(KEY) ?? '{}') } }
  catch { return { collapsed: false, auto: false } }
}

export const useSidebarStore = defineStore('sidebar', () => {
  const saved     = load()
  const collapsed = ref(saved.collapsed)
  const auto      = ref(saved.auto)
  // Serialized last value synced with the server, to avoid echoing back.
  let lastSynced: string | null = null

  watch([collapsed, auto], () => {
    const state = { collapsed: collapsed.value, auto: auto.value }
    const ser = JSON.stringify(state)
    try { localStorage.setItem(KEY, ser) } catch {}
    if (ser !== lastSynced) { lastSynced = ser; sendSettings({ sidebar: state }) }
  })

  /** Apply a value pushed from the server without broadcasting it back. */
  function applyRemote(s: { collapsed?: boolean; auto?: boolean }) {
    if (!s || typeof s !== 'object') return
    const next = { collapsed: !!s.collapsed, auto: !!s.auto }
    lastSynced = JSON.stringify(next)
    collapsed.value = next.collapsed
    auto.value = next.auto
  }

  return { collapsed, auto, applyRemote }
})
