<script setup lang="ts">
import { computed } from 'vue'
import MachineNode from './MachineNode.vue'
import { MACHINES } from '@/machines.config'
import { useLiveStore } from '@/stores/live'
import { useRoute } from 'vue-router'

const live = useLiveStore()
const route = useRoute()

const focusSlug = computed(() => {
  const m = route.path.match(/\/machine\/(.+)/)
  return m ? m[1] : null
})
</script>

<template>
  <div class="fp">
    <!-- Exact architectural SVG from design reference — viewBox 1000×820, preserveAspectRatio none
         so every coordinate maps 1:1 to left/top % of the .fp container (÷10 for x, ÷8.2 for y) -->
    <svg class="fp-arch" viewBox="0 0 1000 820" preserveAspectRatio="none">
      <!-- outer hall wall (angled NW corner) -->
      <path d="M175 50 L948 50 L948 770 L52 770 L52 196 Z"
            fill="none" stroke="#3A4250" stroke-width="2.5" vector-effect="non-scaling-stroke"/>
      <!-- warehouse strip vertical + horizontal divider -->
      <path d="M175 50 L175 770 M52 196 L175 196"
            stroke="#2A313C" stroke-width="1.4" vector-effect="non-scaling-stroke" fill="none"/>
      <rect x="52" y="196" width="123" height="574" fill="rgba(91,141,239,.03)"/>
      <!-- warehouse hatch -->
      <g stroke="rgba(255,255,255,.045)" stroke-width="1" vector-effect="non-scaling-stroke">
        <line x1="60" y1="260" x2="175" y2="220"/>
        <line x1="60" y1="340" x2="175" y2="300"/>
        <line x1="60" y1="420" x2="175" y2="380"/>
        <line x1="60" y1="500" x2="175" y2="460"/>
        <line x1="60" y1="580" x2="175" y2="540"/>
        <line x1="60" y1="660" x2="175" y2="620"/>
        <line x1="60" y1="740" x2="175" y2="700"/>
      </g>
      <!-- warehouse columns -->
      <g fill="#39414E">
        <circle cx="95"  cy="300" r="4"/><circle cx="150" cy="300" r="4"/>
        <circle cx="95"  cy="430" r="4"/><circle cx="150" cy="430" r="4"/>
        <circle cx="95"  cy="560" r="4"/><circle cx="150" cy="560" r="4"/>
        <circle cx="95"  cy="690" r="4"/><circle cx="150" cy="690" r="4"/>
      </g>
      <!-- CMM lab room (R. LAB / MITUTOYO) -->
      <rect x="770" y="50" width="178" height="300"
            fill="rgba(91,141,239,.05)" stroke="#3A4250" stroke-width="1.6" vector-effect="non-scaling-stroke"/>
      <!-- meeting / training room bottom-right -->
      <rect x="770" y="470" width="178" height="300"
            fill="rgba(255,255,255,.012)" stroke="#2A313C" stroke-width="1.4" vector-effect="non-scaling-stroke"/>
      <!-- center aisle + cross aisle (dashed) -->
      <g stroke="rgba(255,255,255,.07)" stroke-width="1.4" stroke-dasharray="7 9" vector-effect="non-scaling-stroke">
        <line x1="175" y1="410" x2="770" y2="410"/>
        <line x1="472" y1="80"  x2="472" y2="740"/>
      </g>
      <!-- entrance gap + arrow -->
      <line x1="410" y1="770" x2="535" y2="770" stroke="#0D0F13" stroke-width="6" vector-effect="non-scaling-stroke"/>
      <path d="M472 802 L472 752 M452 772 L472 752 L492 772"
            fill="none" stroke="#5B8DEF" stroke-width="2" vector-effect="non-scaling-stroke"/>
    </svg>

    <!-- Zone / room labels — positions match design reference exactly -->
    <div class="fp-label" style="left:11.4%;top:30%;writing-mode:vertical-rl;letter-spacing:.2em">Gudang · Warehouse</div>
    <div class="fp-roomlabel" style="left:78%;top:6.5%">R. Lab · Mitutoyo</div>
    <div class="fp-roomlabel" style="left:78%;top:58.5%;color:var(--muted-2)">Meeting · Training</div>
    <div class="fp-label" style="left:47.2%;top:99%;color:var(--steel);opacity:.85">Entrance</div>

    <!-- Machine cards — left/top from machines.config match the design HTML exactly -->
    <MachineNode
      v-for="m in MACHINES"
      :key="m.slug"
      :config="m"
      :snap="live.machines[m.slug]"
      :focused="focusSlug === m.slug"
    />
  </div>
</template>
