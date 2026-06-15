<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRoute } from 'vue-router'
import { useSidebarStore } from '@/stores/sidebar'
import { useThemeStore } from '@/stores/theme'
import { useLiveStore } from '@/stores/live'
import { MACHINES } from '@/machines.config'

const sb = useSidebarStore()
const theme = useThemeStore()
const live = useLiveStore()
const route = useRoute()

const machineOpen = ref(route.path.startsWith('/machine'))

const machineList = computed(() =>
  MACHINES.map(m => ({ ...m, status: live.machines[m.slug]?.status ?? 'off' }))
)

function toggleMachineMenu() {
  // In the collapsed rail (data-sb="mini") the submenu is force-hidden by CSS,
  // so the toggle must expand the sidebar first or the machine links stay
  // unreachable (floor-plan nodes were the only way in).
  if (sb.collapsed) {
    sb.collapsed = false
    machineOpen.value = true
    return
  }
  machineOpen.value = !machineOpen.value
}
function isActive(path: string) { return route.path === path }
</script>

<template>
  <aside>
    <div class="logo-area">
      <img class="logo-full" src="/kl-logo.png" alt="Kawan Lama" />
      <img class="logo-mark" src="/kl-mark2.png" alt="KL" />
    </div>

    <nav>
      <RouterLink to="/" class="nav-i" :class="{ active: isActive('/') }">
        <span class="ni-ic">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
            <rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/>
            <rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>
          </svg>
        </span>
        <span class="sb-label">Floor Map</span>
      </RouterLink>

      <div class="nav-group" :class="{ open: machineOpen }">
        <button class="nav-i nav-toggle" :class="{ active: route.path.startsWith('/machine') }" @click="toggleMachineMenu">
          <span class="ni-ic">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
              <path d="M9 3H5a2 2 0 0 0-2 2v4m6-6h10a2 2 0 0 1 2 2v4M9 3v18m0 0h10a2 2 0 0 0 2-2v-4M9 21H5a2 2 0 0 1-2-2v-4m0 0h18"/>
            </svg>
          </span>
          <span class="sb-label">Machines</span>
          <span class="ni-chev sb-label">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><polyline points="9 18 15 12 9 6"/></svg>
          </span>
        </button>
        <div class="submenu">
          <div class="submenu-inner">
            <RouterLink
              v-for="m in machineList" :key="m.slug"
              :to="`/machine/${m.slug}`"
              class="sub-i"
              :class="{ active: route.path === `/machine/${m.slug}` }"
            >
              <span :class="`sub-dot s-${m.status}`"></span>
              <span class="sb-label">{{ m.name.split(' ').slice(0, 2).join(' ') }}</span>
            </RouterLink>
          </div>
        </div>
      </div>

      <RouterLink to="/energy" class="nav-i" :class="{ active: isActive('/energy') }">
        <span class="ni-ic">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
            <polyline points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
          </svg>
        </span>
        <span class="sb-label">Energy</span>
      </RouterLink>
    </nav>

    <div class="sb-foot">
      <div class="legend">
        <div class="lt sb-label">Status Legend</div>
        <div class="lrow"><span class="ldot run"></span><span class="sb-label">Running</span></div>
        <div class="lrow"><span class="ldot sb"></span><span class="sb-label">Standby</span></div>
        <div class="lrow"><span class="ldot off"></span><span class="sb-label">Offline</span></div>
      </div>
      <div class="sb-controls">
        <div class="sb-theme">
          <span class="sb-label">Theme</span>
          <div class="seg">
            <button
              class="seg-b" :class="{ on: theme.mode === 'light' }"
              @click="theme.mode = 'light'" title="Light mode" aria-label="Light mode"
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>
              </svg>
            </button>
            <button
              class="seg-b" :class="{ on: theme.mode === 'dark' }"
              @click="theme.mode = 'dark'" title="Dark mode" aria-label="Dark mode"
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>
              </svg>
            </button>
          </div>
        </div>
        <label class="sb-auto">
          <span class="sb-label">Auto-hide</span>
          <span class="sw">
            <input type="checkbox" :checked="sb.auto" @change="sb.auto = !sb.auto" />
            <i></i>
          </span>
        </label>
        <button class="sb-collapse" @click="sb.collapsed = !sb.collapsed">
          <span class="cc-ic">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" :style="sb.collapsed ? 'transform:scaleX(-1)' : ''">
              <polyline points="15 18 9 12 15 6"/>
            </svg>
          </span>
          <span class="sb-label">{{ sb.collapsed ? 'Expand' : 'Collapse' }}</span>
        </button>
      </div>
    </div>
  </aside>
</template>
