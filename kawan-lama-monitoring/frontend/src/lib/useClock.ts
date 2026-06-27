import { ref, onMounted, onUnmounted } from 'vue'
import { fetchServerTime } from './api'

const DAYS = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday']
const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']

// The dashboard runs on smart TVs whose own clock and timezone are frequently
// unconfigured, so `new Date()` on the TV shows the wrong date/time. Instead we
// sync to the host computer running the API:
//   skewMs   = correction between the TV's epoch clock and the server's instant
//   tzOffMs  = the server's UTC offset, so we render the server's wall clock
//              regardless of what timezone the TV thinks it is in.
// We resync periodically so the display stays correct even if the TV clock drifts.
const RESYNC_MS = 60_000

export function useClock() {
  const timeStr = ref('')
  const dateStr = ref('')

  let skewMs = 0       // serverEpoch - Date.now() at last sync
  let tzOffMs = -new Date().getTimezoneOffset() * 60_000  // fallback: TV's own offset

  async function sync() {
    try {
      const { epoch_ms, utc_offset_minutes } = await fetchServerTime()
      skewMs = epoch_ms - Date.now()
      tzOffMs = utc_offset_minutes * 60_000
    } catch {
      // Server unreachable: keep the last known offsets (or the TV's own on first run).
    }
  }

  function tick() {
    // Correct the TV clock to the server instant, then shift into the server's
    // timezone and read the components with getUTC* so the TV's own timezone
    // never influences what is shown.
    const now = new Date(Date.now() + skewMs + tzOffMs)
    const h = String(now.getUTCHours()).padStart(2, '0')
    const m = String(now.getUTCMinutes()).padStart(2, '0')
    const s = String(now.getUTCSeconds()).padStart(2, '0')
    timeStr.value = `${h}:${m}:${s}`
    dateStr.value = `${DAYS[now.getUTCDay()]}, ${now.getUTCDate()} ${MONTHS[now.getUTCMonth()]} ${now.getUTCFullYear()}`
  }

  let timer: ReturnType<typeof setInterval>
  let resyncTimer: ReturnType<typeof setInterval>
  onMounted(async () => {
    await sync()
    tick()
    timer = setInterval(tick, 1000)
    resyncTimer = setInterval(sync, RESYNC_MS)
  })
  onUnmounted(() => { clearInterval(timer); clearInterval(resyncTimer) })

  return { timeStr, dateStr }
}
