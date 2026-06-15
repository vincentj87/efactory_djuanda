import { ref, onMounted, onUnmounted } from 'vue'

const DAYS = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday']
const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']

export function useClock() {
  const timeStr = ref('')
  const dateStr = ref('')

  function tick() {
    const now = new Date()
    const h = String(now.getHours()).padStart(2, '0')
    const m = String(now.getMinutes()).padStart(2, '0')
    const s = String(now.getSeconds()).padStart(2, '0')
    timeStr.value = `${h}:${m}:${s}`
    dateStr.value = `${DAYS[now.getDay()]}, ${now.getDate()} ${MONTHS[now.getMonth()]} ${now.getFullYear()}`
  }

  let timer: ReturnType<typeof setInterval>
  onMounted(() => { tick(); timer = setInterval(tick, 1000) })
  onUnmounted(() => clearInterval(timer))

  return { timeStr, dateStr }
}
