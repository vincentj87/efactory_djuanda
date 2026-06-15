import { useLiveStore } from '@/stores/live'
import { useThemeStore } from '@/stores/theme'
import { useSidebarStore } from '@/stores/sidebar'

let socket: WebSocket | null = null
let backoff = 1000

// Theme/sidebar are owned by the server and shared across every client. While
// the socket is down we keep the latest unsent change here and flush on open,
// so a toggle made before the connection is ready is never lost.
let pending: any = null

function wsUrl() {
  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  return `${proto}://${location.host}/ws`
}

/** Send a partial settings change to the server (which broadcasts to all clients). */
export function sendSettings(patch: Record<string, unknown>) {
  pending = { ...(pending ?? {}), ...patch }
  flushSettings()
}

function flushSettings() {
  if (pending && socket && socket.readyState === WebSocket.OPEN) {
    socket.send(JSON.stringify({ type: 'set_settings', settings: pending }))
    pending = null
  }
}

function applySettings(s: any) {
  if (!s || typeof s !== 'object') return
  if (s.theme) useThemeStore().applyRemote(s.theme)
  if (s.sidebar) useSidebarStore().applyRemote(s.sidebar)
}

export function connectWS() {
  const store = useLiveStore()

  function open() {
    socket = new WebSocket(wsUrl())

    socket.onopen = () => {
      store.connected = true
      backoff = 1000
      flushSettings() // push any change made while disconnected
    }

    socket.onmessage = (ev) => {
      const msg = JSON.parse(ev.data as string)
      if (msg.type === 'snapshot') store.applySnapshot(msg.machines)
      else if (msg.type === 'update') store.applyUpdate(msg.slug, msg.snapshot)
      else if (msg.type === 'settings') applySettings(msg.settings)
    }

    socket.onclose = () => {
      store.connected = false
      setTimeout(() => { backoff = Math.min(backoff * 2, 10_000); open() }, backoff)
    }

    socket.onerror = () => socket?.close()
  }

  open()
}
