<script setup lang="ts">
// Decorative, non-interactive backdrop that fills the stage behind all content.
// Two layers: a fine dot-grid texture + a faint dotted "globe" graticule that
// reads as a global / connected-factory motif. Purely visual (aria-hidden).
const R = 250
const D2R = Math.PI / 180

// Meridian curves (vertical ellipses) — longitudes either side of the facing meridian.
const meridians = [25, 50, 75].map(lon => ({ rx: R * Math.sin(lon * D2R), ry: R }))

// Parallels (horizontal ellipses) — latitude rings with a slight perspective squash.
const parallels = [-55, -30, 0, 30, 55].map(lat => {
  const rx = R * Math.cos(lat * D2R)
  return { cy: -R * Math.sin(lat * D2R), rx, ry: Math.max(2, rx * 0.11) }
})
</script>

<template>
  <div class="bg-decor" aria-hidden="true">
    <div class="bg-dots"></div>
    <svg class="bg-globe" viewBox="-300 -300 600 600" preserveAspectRatio="xMidYMid meet">
      <defs>
        <radialGradient id="bgGlobeFade" cx="50%" cy="50%" r="50%">
          <stop offset="0%"   stop-color="#fff" stop-opacity="0.95" />
          <stop offset="62%"  stop-color="#fff" stop-opacity="0.55" />
          <stop offset="100%" stop-color="#fff" stop-opacity="0" />
        </radialGradient>
        <mask id="bgGlobeMask">
          <rect x="-300" y="-300" width="600" height="600" fill="url(#bgGlobeFade)" />
        </mask>
      </defs>
      <g class="globe-grid" mask="url(#bgGlobeMask)" fill="none"
         stroke-width="1.4" stroke-dasharray="2 7" stroke-linecap="round">
        <circle cx="0" cy="0" :r="R" />
        <line x1="0" :y1="-R" x2="0" :y2="R" />
        <ellipse v-for="(m, i) in meridians" :key="'m' + i" cx="0" cy="0" :rx="m.rx" :ry="m.ry" />
        <ellipse v-for="(p, i) in parallels" :key="'p' + i" cx="0" :cy="p.cy" :rx="p.rx" :ry="p.ry" />
      </g>
    </svg>
  </div>
</template>

<style scoped>
.bg-decor { position: absolute; inset: 0; z-index: 0; pointer-events: none; overflow: hidden; }

.bg-dots {
  position: absolute; inset: 0;
  background-image: radial-gradient(var(--decor-dot) 1.3px, transparent 1.5px);
  background-size: 34px 34px;
  background-position: -8px -8px;
  -webkit-mask-image: radial-gradient(130% 110% at 50% 36%, #000 30%, transparent 90%);
          mask-image: radial-gradient(130% 110% at 50% 36%, #000 30%, transparent 90%);
}

.globe-grid { stroke: var(--steel); }

.bg-globe {
  position: absolute;
  left: 56%; top: 48%;
  width: 70%; height: 150%;
  transform: translate(-50%, -50%);
  opacity: var(--decor-globe-op);
  filter: drop-shadow(0 0 30px rgba(91, 141, 239, .55))
          drop-shadow(0 0 80px rgba(91, 141, 239, .30));
  transition: opacity .4s ease;
}
:root[data-theme="dark"] .globe-grid { stroke: #8FB4FF; }
</style>
