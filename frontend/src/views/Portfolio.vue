<template>
  <div class="space-y-4">

    <!-- Summary cards -->
    <div class="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
      <div v-for="card in cards" :key="card.label"
        class="glass-bright p-4 rounded-xl space-y-1">
        <p class="text-xs uppercase tracking-widest flex items-center gap-1.5" style="color: var(--text-muted)">
          {{ card.label }}
          <span v-if="card.live" title="Live" class="inline-block w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
        </p>
        <p class="text-xl font-semibold" :style="`color: ${card.color || 'var(--text-primary)'}`">
          {{ card.value }}
        </p>
      </div>
    </div>

    <!-- Snapshot history table -->
    <div class="glass-bright rounded-xl overflow-hidden">

      <!-- Toolbar -->
      <div class="px-5 py-3 border-b flex flex-wrap items-center gap-3" style="border-color: var(--divider)">
        <h2 class="text-xs font-semibold uppercase tracking-widest mr-auto" style="color: var(--text-muted)">
          Snapshot History
        </h2>

        <!-- Date range -->
        <input type="date" v-model="filterFrom" title="From date"
          class="text-xs px-2 py-1.5 rounded-lg outline-none"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-secondary)`" />
        <span class="text-xs" style="color: var(--text-muted)">–</span>
        <input type="date" v-model="filterTo" title="To date"
          class="text-xs px-2 py-1.5 rounded-lg outline-none"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-secondary)`" />

        <!-- Min spot balance -->
        <input type="number" v-model="filterMinSpot" placeholder="Min spot USDT"
          class="text-xs px-2 py-1.5 rounded-lg outline-none w-32"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-secondary)`" />

        <!-- Clear filters -->
        <button v-if="isFiltered" @click="clearFilters"
          class="text-xs px-2.5 py-1.5 rounded-lg transition-all"
          style="background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.2); color: #f87171">
          Clear
        </button>

        <span v-if="loading" class="text-xs" style="color: var(--text-muted)">Loading…</span>
      </div>

      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead>
            <tr class="text-xs uppercase tracking-wider border-b"
              style="color: var(--text-muted); border-color: var(--divider)">
              <th v-for="col in columns" :key="col.key"
                class="px-5 py-2.5 cursor-pointer select-none whitespace-nowrap"
                :class="col.align === 'right' ? 'text-right' : 'text-left'"
                @click="setSort(col.key)">
                {{ col.label }}
                <span v-if="sortKey === col.key" class="ml-1">{{ sortDir === 'asc' ? '↑' : '↓' }}</span>
                <span v-else class="ml-1 opacity-20">↕</span>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="filtered.length === 0 && !loading">
              <td colspan="6" class="text-center px-5 py-8 text-xs" style="color: var(--text-muted)">
                No snapshots match the current filters
              </td>
            </tr>
            <tr v-for="row in paginated" :key="row.snapshot_at"
              class="border-b transition-colors"
              style="border-color: var(--divider)"
              @mouseenter="e => e.currentTarget.style.background='var(--glass-bg)'"
              @mouseleave="e => e.currentTarget.style.background='transparent'">
              <td class="px-5 py-3 text-xs" style="color: var(--text-muted)">{{ fmtTime(row.snapshot_at) }}</td>
              <td class="px-5 py-3 text-right font-medium" style="color: var(--text-primary)">{{ fmt(row.spot_usdt_balance) }}</td>
              <td class="px-5 py-3 text-right" style="color: var(--text-secondary)">{{ fmt(row.spot_usdt_locked) }}</td>
              <td class="px-5 py-3 text-right" style="color: var(--text-secondary)">{{ fmt(row.total_order_margin) }}</td>
              <td class="px-5 py-3 text-right" style="color: var(--text-secondary)">{{ fmt(row.total_futures_margin) }}</td>
              <td class="px-5 py-3 text-right" style="color: var(--text-secondary)">{{ row.active_positions_count }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Pagination controls -->
      <div class="px-5 py-2.5 border-t flex flex-wrap items-center gap-3 text-xs"
        style="border-color: var(--divider); color: var(--text-muted)">

        <!-- Row info -->
        <span class="mr-auto">
          {{ filtered.length === 0 ? '0' : pageStart + 1 }}–{{ pageEnd }} of {{ filtered.length }} rows
          <span v-if="filtered.length !== history.length">({{ history.length }} total)</span>
        </span>

        <!-- Page size selector -->
        <label class="flex items-center gap-1.5">
          Rows per page
          <select v-model="pageSize" @change="currentPage = 1"
            class="px-1.5 py-1 rounded-lg outline-none text-xs"
            :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-secondary)`">
            <option :value="25">25</option>
            <option :value="50">50</option>
            <option :value="100">100</option>
            <option :value="200">200</option>
          </select>
        </label>

        <!-- Prev / page numbers / Next -->
        <div class="flex items-center gap-1">
          <button @click="currentPage--" :disabled="currentPage === 1"
            class="px-2 py-1 rounded-lg transition-all disabled:opacity-30 disabled:cursor-not-allowed"
            :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-secondary)`">
            ‹
          </button>

          <template v-for="p in pageNumbers" :key="p">
            <span v-if="p === '...'" class="px-1" style="color: var(--text-muted)">…</span>
            <button v-else @click="currentPage = p"
              class="px-2 py-1 rounded-lg transition-all min-w-[28px]"
              :style="p === currentPage
                ? 'background: var(--accent, #6366f1); color: #fff; border: 1px solid transparent'
                : `background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-secondary)`">
              {{ p }}
            </button>
          </template>

          <button @click="currentPage++" :disabled="currentPage === totalPages"
            class="px-2 py-1 rounded-lg transition-all disabled:opacity-30 disabled:cursor-not-allowed"
            :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-secondary)`">
            ›
          </button>
        </div>
      </div>
    </div>

    <p v-if="error" class="text-xs px-3 py-2 rounded-lg"
      style="background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.2); color: #ef4444">
      {{ error }}
    </p>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import axios from 'axios'

const summary      = ref(null)
const history      = ref([])
const loading      = ref(false)
const error        = ref(null)
const liveBalance  = ref(null)   // latest payload from /ws/balance

let ws = null

function connectBalanceSocket() {
  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  ws = new WebSocket(`${proto}://${location.host}/ws/balance`)
  ws.onmessage = (e) => {
    try {
      const msg = JSON.parse(e.data)
      if (msg.type === 'balance' || msg.type === 'futures') {
        liveBalance.value = msg.data
      }
    } catch { /* ignore malformed */ }
  }
  ws.onclose = () => {
    // Reconnect after 3 s if the component is still mounted
    setTimeout(connectBalanceSocket, 3000)
  }
}

onUnmounted(() => {
  if (ws) { ws.onclose = null; ws.close() }
})

// Filters
const filterFrom    = ref('')
const filterTo      = ref('')
const filterMinSpot = ref('')

// Sort
const sortKey = ref('snapshot_at')
const sortDir = ref('desc')

// Pagination
const pageSize    = ref(50)
const currentPage = ref(1)

const fmt = v => v == null ? '—' : Number(v).toFixed(2)

const fmtTime = iso => {
  if (!iso) return '—'
  return new Date(iso).toLocaleString(undefined, {
    year: 'numeric', month: 'short', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit',
    hour12: false,
  })
}

const columns = [
  { key: 'snapshot_at',          label: 'Time',           align: 'left'  },
  { key: 'spot_usdt_balance',    label: 'Spot USDT',      align: 'right' },
  { key: 'spot_usdt_locked',     label: 'Locked',         align: 'right' },
  { key: 'total_order_margin',   label: 'Order Margin',   align: 'right' },
  { key: 'total_futures_margin', label: 'Futures Margin', align: 'right' },
  { key: 'active_positions_count', label: 'Positions',    align: 'right' },
]

function setSort(key) {
  if (sortKey.value === key) {
    sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc'
  } else {
    sortKey.value = key
    sortDir.value = key === 'snapshot_at' ? 'desc' : 'asc'
  }
  currentPage.value = 1
}

const isFiltered = computed(() =>
  filterFrom.value || filterTo.value || filterMinSpot.value !== ''
)

function clearFilters() {
  filterFrom.value    = ''
  filterTo.value      = ''
  filterMinSpot.value = ''
  currentPage.value   = 1
}

const filtered = computed(() => {
  let rows = [...history.value]

  if (filterFrom.value) {
    rows = rows.filter(r => r.snapshot_at >= filterFrom.value)
  }
  if (filterTo.value) {
    // include the full day
    rows = rows.filter(r => r.snapshot_at <= filterTo.value + 'T23:59:59')
  }
  if (filterMinSpot.value !== '') {
    const min = Number(filterMinSpot.value)
    rows = rows.filter(r => Number(r.spot_usdt_balance) >= min)
  }

  const key = sortKey.value
  const dir = sortDir.value === 'asc' ? 1 : -1
  rows.sort((a, b) => {
    const av = a[key] ?? ''
    const bv = b[key] ?? ''
    return av < bv ? -dir : av > bv ? dir : 0
  })

  return rows
})

// Reset to page 1 when filters change
watch([filterFrom, filterTo, filterMinSpot], () => { currentPage.value = 1 })

const totalPages = computed(() => Math.max(1, Math.ceil(filtered.value.length / pageSize.value)))
const pageStart  = computed(() => (currentPage.value - 1) * pageSize.value)
const pageEnd    = computed(() => Math.min(pageStart.value + pageSize.value, filtered.value.length))
const paginated  = computed(() => filtered.value.slice(pageStart.value, pageEnd.value))

const pageNumbers = computed(() => {
  const total = totalPages.value
  const cur   = currentPage.value
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1)
  const pages = new Set([1, total, cur, cur - 1, cur + 1].filter(p => p >= 1 && p <= total))
  const sorted = [...pages].sort((a, b) => a - b)
  const result = []
  let prev = 0
  for (const p of sorted) {
    if (p - prev > 1) result.push('...')
    result.push(p)
    prev = p
  }
  return result
})

// Merge REST snapshot with live socket overrides where available
const cards = computed(() => {
  const s = summary.value
  if (!s) return []

  // Live balance fields pushed by CoinDCX futures socket (keys may vary)
  const live = liveBalance.value ?? {}
  const liveBalance_val  = live.balance          ?? live.wallet_balance      ?? null
  const liveAvailable    = live.available_balance ?? live.available          ?? null

  const futuresBalance   = liveBalance_val  != null ? liveBalance_val  : s.futures_balance
  const futuresAvailable = liveAvailable    != null ? liveAvailable    : s.futures_available

  const pnl = s.unrealised_pnl
  return [
    { label: 'Spot Balance',        value: `$${fmt(s.spot_balance)}` },
    { label: 'Futures Balance',     value: `$${fmt(futuresBalance)}`,
      live: liveBalance_val != null },
    { label: 'Futures Available',   value: `$${fmt(futuresAvailable)}`,
      live: liveAvailable != null },
    { label: 'Available Margin',    value: `$${fmt(s.available_margin)}` },
    { label: 'Locked Margin',       value: `$${fmt(s.used_margin)}` },
    { label: 'Order Margin',        value: `$${fmt(s.order_margin)}` },
    { label: 'User Margin',         value: `$${fmt(s.user_margin)}` },
    { label: 'Active Positions',    value: s.active_positions },
    { label: 'Unrealised PnL',      value: `${pnl >= 0 ? '+' : ''}$${fmt(pnl)}`,
      color: pnl >= 0 ? '#34d399' : '#f87171' },
  ]
})

async function load() {
  loading.value = true
  error.value   = null
  try {
    const [s, h] = await Promise.all([
      axios.get('/api/portfolio/summary'),
      axios.get('/api/portfolio/history?limit=200'),
    ])
    summary.value = s.data
    history.value = h.data
  } catch (e) {
    error.value = e?.response?.data?.detail ?? 'Failed to load portfolio data'
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  load()
  connectBalanceSocket()
})
</script>
