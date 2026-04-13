<template>
  <div class="flex h-screen overflow-hidden theme-root" :class="{ light: isLight }" v-if="route.path === '/login'">
    <router-view />
  </div>
  <div class="flex h-screen overflow-hidden theme-root" :class="{ light: isLight }" v-else>

    <!-- Ambient background orbs -->
    <div class="fixed inset-0 pointer-events-none overflow-hidden">
      <div class="absolute -top-32 -left-32 w-96 h-96 rounded-full transition-all duration-500"
        :style="`opacity:1; background: radial-gradient(circle, var(--orb-1) 0%, transparent 70%); filter: blur(60px)`"></div>
      <div class="absolute top-1/2 -right-32 w-80 h-80 rounded-full transition-all duration-500"
        :style="`opacity:1; background: radial-gradient(circle, var(--orb-2) 0%, transparent 70%); filter: blur(60px)`"></div>
      <div class="absolute -bottom-20 left-1/3 w-72 h-72 rounded-full transition-all duration-500"
        :style="`opacity:1; background: radial-gradient(circle, var(--orb-3) 0%, transparent 70%); filter: blur(60px)`"></div>
    </div>

    <!-- Sidebar -->
    <aside
      class="relative flex flex-col flex-shrink-0 transition-all duration-300 border-r z-20"
      :class="collapsed ? 'w-16' : 'w-56'"
      :style="`background: var(--sidebar-bg); border-color: var(--sidebar-border); backdrop-filter: blur(20px)`"
    >
      <!-- Logo -->
      <div class="flex items-center gap-3 px-4 py-4 border-b" :style="`border-color: var(--divider)`">
        <div class="w-8 h-8 rounded-lg flex items-center justify-center text-white text-xs font-bold flex-shrink-0"
          style="background: linear-gradient(135deg, #3b82f6, #8b5cf6); box-shadow: 0 0 16px rgba(59,130,246,0.4)">
          CX
        </div>
        <span v-if="!collapsed" class="font-semibold text-sm truncate tracking-wide"
          :style="`color: var(--text-primary)`">CoinDCX</span>
      </div>

      <!-- Nav -->
      <nav class="flex-1 py-4 space-y-0.5 px-2 overflow-y-auto">
        <div v-for="group in menu" :key="group.label">
          <p v-if="!collapsed" class="text-xs font-semibold uppercase tracking-widest px-2 pt-4 pb-2"
            :style="`color: var(--text-muted)`">
            {{ group.label }}
          </p>
          <div v-else class="my-3 mx-2 h-px" :style="`background: var(--divider)`"></div>

          <router-link
            v-for="item in group.items"
            :key="item.to"
            :to="item.to"
            class="flex items-center gap-3 px-2 py-2 rounded-lg text-sm transition-all duration-200 relative"
            :class="$route.path === item.to ? 'active-nav' : 'inactive-nav'"
            :title="collapsed ? item.label : ''"
          >
            <span class="text-base flex-shrink-0 w-5 text-center relative">
              {{ item.icon }}
              <span v-if="item.to === '/alerts' && unreadAlerts > 0"
                class="absolute -top-1 -right-1 w-3.5 h-3.5 rounded-full text-white flex items-center justify-center"
                style="background: #ef4444; font-size: 8px; font-weight: 700; line-height: 1">
                {{ unreadAlerts > 9 ? '9+' : unreadAlerts }}
              </span>
            </span>
            <span v-if="!collapsed" class="truncate">{{ item.label }}</span>
            <span v-if="$route.path === item.to && !collapsed"
              class="absolute right-2 w-1.5 h-1.5 rounded-full"
              style="background: #3b82f6; box-shadow: 0 0 6px #3b82f6">
            </span>
          </router-link>
        </div>
      </nav>

      <!-- Bottom: status + logout + collapse -->
      <div class="border-t px-3 py-3 space-y-2" :style="`border-color: var(--divider)`">
        <div v-if="!collapsed" class="flex items-center gap-2 px-2">
          <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse flex-shrink-0"
            style="box-shadow: 0 0 6px #34d399"></span>
          <span class="text-xs" :style="`color: var(--text-muted)`">{{ lastSync }}</span>
        </div>

        <!-- Logout -->
        <button
          @click="logout"
          class="w-full flex items-center gap-2 px-2 py-2 rounded-lg text-xs font-medium transition-all duration-200"
          :class="collapsed ? 'justify-center' : ''"
          :title="collapsed ? 'Logout' : ''"
          style="color: #ef4444; border: 1px solid rgba(239,68,68,0.15)"
          @mouseenter="e => e.currentTarget.style.background='rgba(239,68,68,0.08)'"
          @mouseleave="e => e.currentTarget.style.background='transparent'"
        >
          <span class="text-sm flex-shrink-0">⏻</span>
          <span v-if="!collapsed">Logout</span>
        </button>

        <button
          @click="collapsed = !collapsed"
          class="w-full flex items-center justify-center py-1.5 rounded-lg text-xs transition-all duration-200"
          :style="`color: var(--text-muted)`"
        >
          {{ collapsed ? '→' : '←' }}
        </button>
      </div>
    </aside>

    <!-- Main content -->
    <div class="flex-1 flex flex-col overflow-hidden">

      <!-- Top bar -->
      <header class="flex items-center justify-between px-6 py-3 flex-shrink-0 border-b z-10"
        :style="`background: var(--header-bg); border-color: var(--divider); backdrop-filter: blur(20px)`">
        <h1 class="text-sm font-semibold tracking-wide" :style="`color: var(--text-primary)`">
          {{ currentTitle }}
        </h1>
        <div class="flex items-center gap-3">
          <!-- Theme toggle -->
          <button
            @click="toggleTheme"
            class="flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium transition-all duration-200"
            :style="`background: var(--glass-bg); border: 1px solid var(--glass-border); color: var(--text-secondary)`"
          >
            <span>{{ isLight ? '🌙' : '☀️' }}</span>
            <span>{{ isLight ? 'Dark' : 'Light' }}</span>
          </button>

          <span class="flex items-center gap-1.5 text-xs px-3 py-1 rounded-full"
            style="background: rgba(52,211,153,0.1); border: 1px solid rgba(52,211,153,0.2); color: #34d399">
            <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
            LIVE
          </span>
          <span class="text-xs" :style="`color: var(--text-muted)`">
            Sync <span :style="`color: var(--text-secondary)`">{{ lastSync }}</span>
          </span>
        </div>
      </header>

      <!-- Page -->
      <main class="flex-1 overflow-y-auto p-6">
        <router-view />
      </main>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import axios from 'axios'

const collapsed = ref(false)
const lastSync  = ref('--:--:--')
const unreadAlerts = ref(0)

async function fetchUnreadCount() {
  try {
    const res = await axios.get('/api/alerts/unread-count')
    unreadAlerts.value = res.data.count
  } catch { /* ignore */ }
}
const route     = useRoute()
const router    = useRouter()

function logout() {
  localStorage.removeItem('auth')
  router.push('/login')
}

// ── Theme ──────────────────────────────────────────────────────────────────────
const isLight = ref(localStorage.getItem('theme') === 'light')

function toggleTheme() {
  isLight.value = !isLight.value
  localStorage.setItem('theme', isLight.value ? 'light' : 'dark')
  applyTheme()
}

function applyTheme() {
  if (isLight.value) {
    document.documentElement.classList.add('light')
  } else {
    document.documentElement.classList.remove('light')
  }
}

// ── Menu ───────────────────────────────────────────────────────────────────────
const menu = [
  {
    label: 'Core',
    items: [
      { to: '/',             label: 'Dashboard',      icon: '⚡' },
      { to: '/positions',    label: 'Positions',      icon: '◈' },
      { to: '/portfolio',    label: 'Portfolio',      icon: '◑' },
      { to: '/alerts',       label: 'Alerts',         icon: '🔔' },
    ]
  },
  {
    label: 'History',
    items: [
      { to: '/transactions', label: 'Transactions',   icon: '⇄' },
      { to: '/pnl',          label: 'PnL History',    icon: '↗' },
    ]
  },
  {
    label: 'Market',
    items: [
      { to: '/trading',      label: 'Trading',        icon: '◈' },
      { to: '/watchlist',    label: 'Watchlist',      icon: '★' },
      { to: '/chart',        label: 'Chart Explorer', icon: '▦' },
    ]
  },
  {
    label: 'Account',
    items: [
      { to: '/margin',       label: 'Margin Summary', icon: '◎' },
      { to: '/settings',     label: 'Settings',       icon: '⚙' },
    ]
  }
]

const titles = {
  '/':             'Dashboard',
  '/positions':    'Open Positions',
  '/portfolio':    'Portfolio',
  '/transactions': 'Transactions',
  '/pnl':          'PnL History',
  '/watchlist':    'Watchlist',
  '/chart':        'Chart Explorer',
  '/margin':       'Margin Summary',
  '/settings':     'Settings',
  '/trading':      'Trading',
  '/alerts':       'Signal Alerts',
}

const currentTitle = computed(() => titles[route.path] || 'Dashboard')

onMounted(async () => {
  applyTheme()
  setInterval(() => {
    lastSync.value = new Date().toTimeString().slice(0, 8)
  }, 1000)

  fetchUnreadCount()
  setInterval(fetchUnreadCount, 60_000)

  // If not already logged in locally, check if the backend auto-logged in from .env
  if (!localStorage.getItem('auth')) {
    try {
      const res = await axios.get('/auth/status')
      if (res.data.authenticated) {
        localStorage.setItem('auth', JSON.stringify({ user: res.data.user }))
        if (router.currentRoute.value.path === '/login') {
          router.push('/')
        }
      }
    } catch {
      // backend not reachable — stay on current route
    }
  }
})
</script>

<style>
.theme-root {
  background: radial-gradient(ellipse at top left, var(--bg-base-2) 0%, var(--bg-base) 50%, var(--bg-base-3) 100%);
  transition: background 0.3s;
}
</style>
