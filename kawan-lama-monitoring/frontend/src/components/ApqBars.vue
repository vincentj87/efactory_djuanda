<script setup lang="ts">
const props = defineProps<{ a: number; p: number; q: number }>()

function fmt(v: number) { return `${(v * 100).toFixed(1)}%` }
function pct(v: number) { return `${Math.min(100, v * 100).toFixed(1)}%` }
</script>

<template>
  <div class="apq">
    <div class="row tt-a">
      <div class="top"><span class="k">Availability</span><span class="p">{{ fmt(a) }}</span></div>
      <div class="bar"><i :style="`width:${pct(a)}`"></i></div>
    </div>
    <div class="row tt-p">
      <div class="top"><span class="k">Performance</span><span class="p">{{ fmt(p) }}</span></div>
      <div class="bar"><i :style="`width:${pct(p)}`"></i></div>
    </div>
    <div class="row tt-q">
      <div class="top"><span class="k">Quality</span><span class="p">{{ fmt(q) }}</span></div>
      <div class="bar"><i :style="`width:${pct(q)}`"></i></div>
    </div>
  </div>
</template>
