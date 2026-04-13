import { createRouter, createWebHistory } from 'vue-router'
import Login         from '@/views/Login.vue'
import Dashboard     from '@/views/Dashboard.vue'
import Positions     from '@/views/Positions.vue'
import Portfolio     from '@/views/Portfolio.vue'
import Transactions  from '@/views/Transactions.vue'
import PnlHistory    from '@/views/PnlHistory.vue'
import Watchlist     from '@/views/Watchlist.vue'
import ChartExplorer from '@/views/ChartExplorer.vue'
import MarginSummary from '@/views/MarginSummary.vue'
import Settings      from '@/views/Settings.vue'
import Trading       from '@/views/Trading.vue'
import Alerts        from '@/views/Alerts.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login',       component: Login,         name: 'login',        meta: { public: true } },
    { path: '/',            component: Dashboard,     name: 'dashboard' },
    { path: '/positions',   component: Positions,     name: 'positions' },
    { path: '/portfolio',   component: Portfolio,     name: 'portfolio' },
    { path: '/transactions',component: Transactions,  name: 'transactions' },
    { path: '/pnl',         component: PnlHistory,    name: 'pnl' },
    { path: '/watchlist',   component: Watchlist,     name: 'watchlist' },
    { path: '/chart',       component: ChartExplorer, name: 'chart' },
    { path: '/margin',      component: MarginSummary, name: 'margin' },
    { path: '/settings',    component: Settings,      name: 'settings' },
    { path: '/trading',     component: Trading,       name: 'trading' },
    { path: '/alerts',      component: Alerts,        name: 'alerts' },
  ]
})

// Guard: redirect to /login if not authenticated
router.beforeEach((to) => {
  const isAuthenticated = !!localStorage.getItem('auth')
  if (!to.meta.public && !isAuthenticated) return '/login'
  if (to.path === '/login' && isAuthenticated) return '/'
})

export default router
