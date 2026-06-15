// Design system is authored against a 1080px-tall canvas. We keep the height
// fixed and let the width flex to the actual viewport so the dashboard fills
// any resolution (FHD, 2K, 4K, 16:10 laptops, ultrawide) with NO black bands.
//
// Scaling is uniform (single `scale(s)`), so circles/donuts never distort.
//   - s = vh / H        → vertical always fills the screen exactly
//   - stage width = vw / s → after scaling the stage spans the full viewport
// On a 16:9 viewport this reproduces the original 1920×1080 layout exactly.
// On a very narrow/portrait viewport we fall back to width-fit so content
// never clips horizontally.
const H = 1080
const MIN_W = 1280 // narrowest usable design width before we letterbox vertically
const MAX_W = 3200 // guard against absurd ultrawide stretching

export function stageFit() {
  function fit() {
    const vw = window.innerWidth
    const vh = window.innerHeight
    if (!vw || !vh) { requestAnimationFrame(fit); return }
    const el = document.getElementById('stage')
    if (!el) return

    let s = vh / H
    let w = vw / s

    // Too narrow: fit to width instead so nothing clips horizontally.
    if (w < MIN_W) { w = MIN_W; s = vw / MIN_W }
    // Too wide: cap the design width so the layout doesn't stretch endlessly.
    else if (w > MAX_W) { w = MAX_W }

    // Snap the stage width to an even integer so translate(-50%) resolves to a
    // whole pixel. An odd width parks the entire stage on a half-pixel, which
    // smears every 1px border, beacon and toggle — the "shifted / not aligned"
    // look the user sees, and it changes with every viewport size.
    w = Math.round(w / 2) * 2

    el.style.width = `${w}px`
    el.style.height = `${H}px`
    el.style.transform = `translate(-50%,-50%) scale(${s})`
  }
  fit()
  window.addEventListener('resize', fit)
}
