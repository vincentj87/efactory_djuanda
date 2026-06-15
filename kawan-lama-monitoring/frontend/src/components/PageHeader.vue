<script setup lang="ts">
import { useClock } from '@/lib/useClock'
import { useLiveStore } from '@/stores/live'
import { computed } from 'vue'

defineProps<{ title: string; subtitle?: string }>()

const { timeStr, dateStr } = useClock()
const live = useLiveStore()

const running = computed(() => Object.values(live.machines).filter(m => m.status === 'run').length)
const total   = computed(() => Object.values(live.machines).length)
</script>

<template>
  <header>
    <div class="h-titles">
      <h1 v-html="title"></h1>
      <span class="sub" v-if="subtitle">{{ subtitle }}</span>
      <slot name="left"></slot>
    </div>
    <slot></slot>
    <div class="h-right">
      <div class="sysbox">
        <span class="lab">System</span>
        <span class="pill">
          <span class="pdot"></span>
          {{ live.connected ? 'LIVE' : 'OFFLINE' }}
        </span>
      </div>
      <div class="sysbox">
        <span class="lab">Active</span>
        <span class="pill" style="background:var(--steel-soft);color:var(--steel);border-color:rgba(91,141,239,.3)">
          <span class="num">{{ running }}/{{ total }}</span>
        </span>
      </div>
      <div class="clock">
        <span class="t">{{ timeStr }}</span>
        <span class="d">{{ dateStr }}</span>
      </div>
    </div>
  </header>
</template>
