import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { MachineSnapshot } from '@/lib/types'

export const useLiveStore = defineStore('live', () => {
  const machines   = ref<Record<string, MachineSnapshot>>({})
  const connected  = ref(false)
  const lastUpdate = ref<string | null>(null)

  function applySnapshot(list: MachineSnapshot[]) {
    for (const m of list) machines.value[m.slug] = m
    lastUpdate.value = new Date().toISOString()
  }

  function applyUpdate(slug: string, snapshot: MachineSnapshot) {
    machines.value[slug] = snapshot
    lastUpdate.value = new Date().toISOString()
  }

  /** Seed machines the WS hasn't delivered yet (REST fallback so the floor
   *  plan shows DB statuses even before/without a socket). Never overwrites
   *  a live snapshot. */
  function seedMissing(list: MachineSnapshot[]) {
    for (const m of list) {
      if (!machines.value[m.slug]) machines.value[m.slug] = m
    }
  }

  return { machines, connected, lastUpdate, applySnapshot, applyUpdate, seedMissing }
})
