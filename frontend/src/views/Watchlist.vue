<template>
  <div class="space-y-4">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <div class="flex items-center gap-3">
        <h2 class="text-sm font-semibold uppercase tracking-wider" :style="`color: var(--text-muted)`">
          Futures Watchlist
        </h2>
        <span v-if="wsConnected" class="flex items-center gap-1 text-xs" style="color: #34d399">
          <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"
            style="box-shadow: 0 0 5px #34d399"></span>
          LIVE
        </span>
        <span v-else-if="loading" class="text-xs animate-pulse" :style="`color: var(--text-muted)`">Loading…</span>
        <span v-else class="text-xs" style="color: #f59e0b">● Connecting…</span>
      </div>
      <div class="flex items-center gap-2">
        <span class="text-xs" :style="`color: var(--text-muted)`">{{ markets.length }} pairs</span>
        <input
          v-model="filter"
          placeholder="Filter symbol…"
          class="text-xs rounded-lg px-3 py-1.5 focus:outline-none w-36"
          :style="`background: var(--glass-bg); border: 1px solid var(--glass-border); color: var(--text-primary)`"
        />
      </div>
    </div>

    <!-- Table -->
    <div class="rounded-xl overflow-hidden" :style="`background: var(--glass-bg); border: 1px solid var(--glass-border)`">
      <div class="overflow-x-auto">
        <table class="w-full text-xs">
          <thead>
            <tr :style="`border-bottom: 1px solid var(--divider)`">
              <th
                v-for="col in columns" :key="col.key"
                class="py-3 px-4 font-semibold uppercase tracking-wider cursor-pointer select-none"
                :class="col.right ? 'text-right' : 'text-left'"
                :style="`color: var(--text-muted)`"
                @click="setSort(col.key)"
              >
                {{ col.label }}
                <span v-if="sortKey === col.key">{{ sortDir === 1 ? ' ↑' : ' ↓' }}</span>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="m in filtered" :key="m.pair"
              class="transition-colors"
              :style="`border-bottom: 1px solid var(--divider)`"
            >
              <td class="py-2.5 px-4 font-semibold" :style="`color: var(--text-primary)`">
                {{ formatPair(m.pair) }}
              </td>
              <td class="py-2.5 px-4 text-right font-mono" :style="`color: var(--text-primary)`">
                {{ m.price ? fmtPrice(m.price) : '—' }}
              </td>
              <!-- Change % computed from open vs close -->
              <td class="py-2.5 px-4 text-right font-semibold"
                :style="`color: ${(m.close >= m.open) ? '#10b981' : '#ef4444'}`">
                {{ m.open ? ((m.close - m.open) / m.open * 100).toFixed(2) + '%' : '—' }}
              </td>
              <td class="py-2.5 px-4 text-right" :style="`color: var(--text-secondary)`">
                {{ m.volume ? fmtVol(m.volume) : '—' }}
              </td>
              <td class="py-2.5 px-4 text-right font-mono" :style="`color: var(--text-muted)`">
                {{ m.high ? fmtPrice(m.high) : '—' }}
              </td>
              <td class="py-2.5 px-4 text-right font-mono" :style="`color: var(--text-muted)`">
                {{ m.low ? fmtPrice(m.low) : '—' }}
              </td>
              <td class="py-2.5 px-4 text-right" :style="`color: var(--text-muted)`">
                {{ m.trades ?? '—' }}
              </td>
            </tr>
            <tr v-if="!filtered.length && !loading">
              <td colspan="7" class="py-8 text-center text-xs" :style="`color: var(--text-muted)`">
                No symbols match "{{ filter }}"
              </td>
            </tr>
            <tr v-if="loading">
              <td colspan="7" class="py-8 text-center text-xs animate-pulse" :style="`color: var(--text-muted)`">
                Subscribing to live streams…
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import axios from 'axios'

const filter      = ref('')
const loading     = ref(true)
const wsConnected = ref(false)

// { pair, price, open, close, high, low, volume, trades }
const markets = ref([])
const marketMap = {}   // pair → index in markets.value for O(1) updates

const sortKey = ref('volume')
const sortDir = ref(-1)

const columns = [
  { key: 'pair',   label: 'Symbol',     right: false },
  { key: 'price',  label: 'Price',      right: true  },
  { key: 'change', label: '24h Change', right: true  },
  { key: 'volume', label: 'Volume',     right: true  },
  { key: 'high',   label: 'High',       right: true  },
  { key: 'low',    label: 'Low',        right: true  },
  { key: 'trades', label: 'Trades',     right: true  },
]

function setSort(key) {
  if (sortKey.value === key) sortDir.value *= -1
  else { sortKey.value = key; sortDir.value = -1 }
}

const filtered = computed(() => {
  const q = filter.value.toUpperCase()
  let rows = markets.value.filter(m => m.pair.includes(q) || formatPair(m.pair).includes(q))
  const k = sortKey.value
  rows = [...rows].sort((a, b) => {
    const av = a[k] ?? 0
    const bv = b[k] ?? 0
    if (av < bv) return sortDir.value
    if (av > bv) return -sortDir.value
    return 0
  })
  return rows
})

// ── Seed: fetch active USDT futures instruments from our backend ──────────────
async function fetchInstruments() {
  try {
    const res = await axios.get('/api/instruments')
    const pairs = Array.isArray(res.data)
      ? res.data.filter(p => typeof p === 'string' ? p.endsWith('_USDT') : p.pair?.endsWith('_USDT'))
      : []

    markets.value = pairs.map(p => {
      const pair = typeof p === 'string' ? p : p.pair
      return { pair, price: null, open: null, close: null, high: null, low: null, volume: null, trades: null }
    })

    markets.value.forEach((m, i) => { marketMap[m.pair] = i })
    return markets.value.map(m => m.pair)
  } catch (e) {
    console.error('Failed to fetch instruments', e)
    return []
  }
}

// ── CoinDCX WebSocket via backend /ws/candles ─────────────────────────────────
// Subscribe all pairs to 1m candles — gives us live OHLCV data
let ws = null
let reconnectTimer = null
let subscribedPairs = []

function connectWs(pairs) {
  if (ws) { ws.onclose = null; ws.close(); ws = null }
  clearTimeout(reconnectTimer)

  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  ws = new WebSocket(`${proto}://${location.host}/ws/candles`)

  ws.onopen = () => {
    wsConnected.value = true
    loading.value = false
    // Subscribe all pairs to 1m candle stream
    for (const pair of pairs) {
      ws.send(JSON.stringify({ action: 'subscribe', channel: `${pair}_1m` }))
    }
  }

  ws.onmessage = (evt) => {
    try {
      const msg = JSON.parse(evt.data)
      if (msg.type !== 'candlestick' && msg.type !== 'snapshot') return
      // channel is like "B-ETH_USDT_1m" — extract pair
      const channel = msg.channel ?? ''
      const pair = channel.replace(/_1m$/, '')
      const idx = marketMap[pair]
      if (idx === undefined) return

      const d = msg.data
      const m = markets.value[idx]
      m.price  = parseFloat(d.close)
      m.close  = parseFloat(d.close)
      m.open   = parseFloat(d.open)
      m.high   = parseFloat(d.high)
      m.low    = parseFloat(d.low)
      m.volume = parseFloat(d.quote_volume)   // USDT volume
      m.trades = null
    } catch {}
  }

  ws.onerror = () => { wsConnected.value = false }

  ws.onclose = () => {
    wsConnected.value = false
    reconnectTimer = setTimeout(() => connectWs(subscribedPairs), 3000)
  }
}

function disconnectWs() {
  clearTimeout(reconnectTimer)
  if (ws) { ws.onclose = null; ws.close(); ws = null }
  wsConnected.value = false
}

// ── Helpers ───────────────────────────────────────────────────────────────────
function formatPair(pair) {
  return pair.replace('B-', '').replace('_', '/')
}

function fmtPrice(v) {
  if (!v) return '—'
  if (v >= 1000) return v.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  if (v >= 1)    return v.toFixed(4)
  return v.toPrecision(4)
}

function fmtVol(v) {
  if (!v) return '—'
  if (v >= 1e9) return (v / 1e9).toFixed(2) + 'B'
  if (v >= 1e6) return (v / 1e6).toFixed(1) + 'M'
  if (v >= 1e3) return (v / 1e3).toFixed(1) + 'K'
  return v.toFixed(0)
}

// ── Lifecycle ─────────────────────────────────────────────────────────────────
onMounted(async () => {
  subscribedPairs = await fetchInstruments()
  if (subscribedPairs.length) {
    connectWs(subscribedPairs)
  } else {
    loading.value = false
  }
})

onUnmounted(() => {
  disconnectWs()
})
</script>
