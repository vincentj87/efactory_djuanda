<script setup lang="ts">
import AppSidebar from '@/components/AppSidebar.vue'
import BgDecor from '@/components/BgDecor.vue'
import { onMounted, watchEffect } from 'vue'
import { useRoute } from 'vue-router'
import { fetchMachines } from '@/lib/api'
import { stageFit } from '@/lib/stageFit'
import { connectWS } from '@/lib/ws'
import { useLiveStore } from '@/stores/live'
import { useSidebarStore } from '@/stores/sidebar'

const route = useRoute()
const sb = useSidebarStore()
const live = useLiveStore()

onMounted(() => {
  stageFit()
  connectWS()
  // REST seed: floor-plan statuses straight from efactory.machine_status_current
  // (via /api/machines summaries) in case the WS snapshot is slow or down.
  fetchMachines().then(list => live.seedMissing(list)).catch(() => {})
})

watchEffect(() => {
  document.body.dataset.page = (route.meta.page as string) ?? ''
})
</script>

<template>
  <div id="stageWrap">
    <div id="stage" :data-sb="sb.collapsed ? 'mini' : sb.auto ? 'auto' : 'open'">
      <BgDecor />
      <AppSidebar />
      <main>
        <RouterView />
      </main>
    </div>
  </div>
</template>
