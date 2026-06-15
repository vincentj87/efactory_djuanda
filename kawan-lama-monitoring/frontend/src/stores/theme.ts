import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import { sendSettings } from '@/lib/ws'

const KEY = 'kl_theme_v1'
export type ThemeMode = 'dark' | 'light'

// localStorage is only a fast-paint cache so the first frame isn't the wrong
// theme. The real source of truth is the server, which pushes the shared theme
// over the WebSocket and overrides this on connect. See stores/sidebar.ts and
// api/settings.py.
function load(): ThemeMode {
  try {
    const v = localStorage.getItem(KEY)
    if (v === 'light' || v === 'dark') return v
  } catch {}
  return 'dark'
}

function apply(mode: ThemeMode) {
  document.documentElement.dataset.theme = mode
}

export const useThemeStore = defineStore('theme', () => {
  const mode = ref<ThemeMode>(load())
  // Last value received from / sent to the server, to avoid echoing a remote
  // update straight back and looping.
  let lastSynced: ThemeMode | null = null
  apply(mode.value)

  watch(mode, m => {
    apply(m)
    try { localStorage.setItem(KEY, m) } catch {}
    if (m !== lastSynced) { lastSynced = m; sendSettings({ theme: m }) }
  })

  /** Apply a value pushed from the server without broadcasting it back. */
  function applyRemote(m: ThemeMode) {
    if (m !== 'light' && m !== 'dark') return
    lastSynced = m
    if (m === mode.value) { apply(m); return }
    mode.value = m
  }

  function toggle() { mode.value = mode.value === 'dark' ? 'light' : 'dark' }

  return { mode, toggle, applyRemote }
})
