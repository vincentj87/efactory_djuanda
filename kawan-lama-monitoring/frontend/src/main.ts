import { createApp } from 'vue'
import { createPinia } from 'pinia'
import router from './router'
import App from './App.vue'
import './styles/tokens.css'
import './styles/base.css'

// Apply persisted theme before first paint to avoid a flash of the wrong theme.
try {
  const t = localStorage.getItem('kl_theme_v1')
  document.documentElement.dataset.theme = (t === 'light' || t === 'dark') ? t : 'dark'
} catch { document.documentElement.dataset.theme = 'dark' }

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.mount('#app')
