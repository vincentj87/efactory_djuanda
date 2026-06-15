import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/',              component: () => import('./pages/Dashboard.vue'),   meta: { page: 'dashboard' } },
    { path: '/energy',        component: () => import('./pages/Energy.vue'),      meta: { page: 'energy'    } },
    { path: '/machine/:slug', component: () => import('./pages/MachineDetail.vue'), meta: { page: 'detail'  } },
  ],
})

export default router
