import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

// The dashboard must stay fully usable even when the FastAPI backend (:8000) is
// not running — the floor plan, panels and layout all render from static config,
// only the live numbers go blank. The catch is Vite's dev-server proxy: with a
// down target, an unhandled `ECONNREFUSED` on the proxy (especially the `ws:true`
// WebSocket proxy) can crash the dev server itself, which blanks the WHOLE page.
// The `configure` error handlers below swallow those errors so the dev server
// keeps serving the app regardless of backend state. This also guarantees the
// page behaves identically on http://localhost:5173 and http://<lan-ip>:5173,
// since both go through the same proxy to the same target.
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: {
    host: true, // listen on 0.0.0.0 so the LAN IP works (same as `vite --host`)
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        configure: (proxy) => {
          proxy.on('error', (_err, _req, res) => {
            // Backend down: respond with a soft 503 instead of crashing the dev
            // server. The frontend already falls back to blank/placeholder values.
            const r = res as any
            if (r && typeof r.writeHead === 'function' && !r.headersSent) {
              r.writeHead(503, { 'Content-Type': 'application/json' })
              r.end(JSON.stringify({ error: 'api_unavailable' }))
            } else if (r && typeof r.destroy === 'function') {
              r.destroy()
            }
          })
        },
      },
      '/ws': {
        target: 'ws://localhost:8000',
        ws: true,
        configure: (proxy) => {
          // Swallow WebSocket proxy errors when the backend is down. Without this
          // the unhandled 'error' event can take down the whole dev server.
          proxy.on('error', () => {})
        },
      },
    },
  },
})
