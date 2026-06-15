<script setup lang="ts">
import type { MachineConfig } from '@/machines.config'
import type { MachineSnapshot } from '@/lib/types'

const props = defineProps<{
  config: MachineConfig
  snap: MachineSnapshot | undefined
  focused?: boolean
}>()

// Exact brand / model labels matching the design reference HTML
const LABELS: Record<string, { brand: string; model: string }> = {
  'mazak-integrex':  { brand: 'Mazak',      model: 'Integrex i-200S'  },
  'mazak-vcn530':    { brand: 'Mazak',      model: 'VCN-530C'         },
  'gut-feeler':      { brand: 'GUT Feeler', model: 'GV-403'           },
  'fanuc-robot':     { brand: 'FANUC',      model: 'Robot Cell'        },
  'mitutoyo-cmm':    { brand: 'Mitutoyo',   model: 'Crysta-Apex S'    },
  'trubend':         { brand: 'TruBend',    model: '5170'              },
  'panasonic-weld':  { brand: 'Panasonic',  model: 'Welding Cell'      },
  'packaging':       { brand: 'Packaging',  model: 'Auto Line'         },
  'pudu-amr':        { brand: 'PUDU AMR',   model: 'T300'              },
}

const label  = () => LABELS[props.config.slug] ?? { brand: props.config.name, model: props.config.type }
const status = () => props.snap?.status ?? 'off'

const ICONS: Record<string, string> = {
  cnc:   `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="4" y="13" width="16" height="7" rx="1"/><path d="M12 13V7M9 4h6M12 7l-2-3M12 7l2-3"/></svg>`,
  cmm:   `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M4 6h16M5 6v12M19 6v12M4 18h16M12 6v7"/><circle cx="12" cy="15" r="1.6"/></svg>`,
  robot: `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M5 21h6M7 21v-5l8-6"/><rect x="13" y="7" width="6" height="4" rx="1" transform="rotate(36 16 9)"/><circle cx="7" cy="16" r="1.6"/></svg>`,
  press: `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M4 5h16M7 5v5l5 3 5-3V5M4 20h16"/></svg>`,
  pack:  `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M3 8l9-4 9 4-9 4-9-4zM3 8v8l9 4 9-4V8M12 12v8"/></svg>`,
  amr:   `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="3" y="8" width="18" height="7" rx="1.5"/><circle cx="8" cy="18" r="1.8"/><circle cx="16" cy="18" r="1.8"/></svg>`,
}

const statusLabel: Record<string, string> = { run: 'Running', sb: 'Standby', off: 'Offline' }
</script>

<template>
  <RouterLink
    :to="`/machine/${config.slug}`"
    class="mc"
    :class="[`s-${status()}`, { focus: focused }]"
    :style="`left:${config.x}%;top:${config.y}%`"
  >
    <div class="beacon"></div>
    <span class="mc-ic" v-html="ICONS[config.kind]"></span>
    <span class="brand">{{ label().brand }}</span>
    <span class="model">{{ label().model }}</span>
    <span class="mc-st">
      <span style="width:.5em;height:.5em;border-radius:50%;background:currentColor;flex:0 0 auto"></span>
      {{ statusLabel[status()] }}
    </span>
  </RouterLink>
</template>
