<template>
  <div class="space-y-5">

    <!-- Stat cards -->
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
      <div v-for="s in stats" :key="s.label"
        class="glass p-4 relative overflow-hidden transition-all duration-300"
        :style="s.glow ? `box-shadow: 0 0 24px ${s.glowColor}` : ''">
        <div class="absolute top-0 left-0 right-0 h-px"
          :style="`background: linear-gradient(90deg, transparent, ${s.accentColor}, transparent)`"></div>
        <p class="text-xs uppercase tracking-widest mb-2 font-medium" style="color: var(--text-label)">{{ s.label }}</p>
        <p class="text-2xl font-bold tracking-tight" :style="`color: ${s.valueColor}`">{{ s.value }}</p>
        <p class="text-xs mt-1.5 font-medium" :style="`color: ${s.changeColor}`">{{ s.change }}</p>
      </div>
    </div>

    <!-- Portfolio chart -->
    <div class="glass p-5">
      <div class="flex items-start justify-between mb-5 gap-4 flex-wrap">
        <div>
          <p class="text-xs uppercase tracking-widest font-medium mb-1" style="color: var(--text-label)">Portfolio Value</p>
          <p class="text-3xl font-bold tracking-tight" style="color: var(--text-primary)">
            ${{ fmt((summary.spot_balance || 0) + (summary.futures_balance || 0)) }}
            <span class="text-sm font-medium ml-2"
              :style="summary.unrealised_pnl >= 0 ? 'color: #10b981' : 'color: #ef4444'">
              {{ summary.unrealised_pnl >= 0 ? '+' : '' }}${{ fmt(summary.unrealised_pnl) }} unrealised
            </span>
          </p>
        </div>

        <!-- Time-range + custom date filters -->
        <div class="flex flex-wrap items-center gap-2">
          <!-- Preset buttons -->
          <div class="flex gap-1">
            <button v-for="p in presets" :key="p.key"
              @click="setPreset(p.key)"
              class="text-xs px-2.5 py-1 rounded-md font-medium transition-all"
              :style="chartPreset === p.key
                ? 'background: rgba(59,130,246,0.2); color: #3b82f6; border: 1px solid rgba(59,130,246,0.4)'
                : 'background: var(--glass-bg); color: var(--text-muted); border: 1px solid var(--glass-border)'">
              {{ p.label }}
            </button>
          </div>

          <!-- Custom date range -->
          <div class="flex items-center gap-1.5">
            <input type="date" v-model="chartFrom"
              @change="setCustomRange"
              class="text-xs px-2 py-1 rounded-md outline-none"
              :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-secondary)`" />
            <span class="text-xs" style="color: var(--text-muted)">–</span>
            <input type="date" v-model="chartTo"
              @change="setCustomRange"
              class="text-xs px-2 py-1 rounded-md outline-none"
              :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-secondary)`" />
          </div>
        </div>
      </div>

      <div ref="chartEl" style="height: 260px">
        <div v-if="loading" class="flex items-center justify-center h-full text-sm" style="color: var(--text-muted)">
          Loading…
        </div>
        <div v-else-if="!chartHasData" class="flex items-center justify-center h-full text-sm" style="color: var(--text-muted)">
          No data for selected range
        </div>
      </div>
    </div>

    <!-- Positions + Limit Orders + PnL bars -->
    <div class="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-4">

      <!-- Open positions -->
      <div class="glass p-5">
        <div class="flex items-center justify-between mb-4">
          <p class="text-xs uppercase tracking-widest font-medium" style="color: var(--text-label)">Open Positions</p>
          <span class="text-xs px-2 py-0.5 rounded-full font-medium"
            style="background: rgba(59,130,246,0.12); color: #3b82f6; border: 1px solid rgba(59,130,246,0.25)">
            {{ positions.length }} active
          </span>
        </div>
        <table class="w-full text-sm">
          <thead>
            <tr class="text-xs uppercase border-b font-medium" style="color: var(--text-muted); border-color: var(--divider)">
              <th class="text-left pb-2">Pair</th>
              <th class="text-left pb-2">Side</th>
              <th class="text-right pb-2">Entry</th>
              <th class="text-right pb-2">PnL</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="p in positions" :key="p.pair"
              class="border-b transition-colors duration-150 cursor-pointer"
              style="border-color: var(--divider)"
              @mouseenter="e => e.currentTarget.style.background='var(--row-hover)'"
              @mouseleave="e => e.currentTarget.style.background='transparent'">
              <td class="py-3 font-semibold" style="color: var(--text-primary)">{{ p.pair }}</td>
              <td class="py-3">
                <span class="px-2 py-0.5 rounded text-xs font-bold"
                  :style="p.side === 'LONG'
                    ? 'background: rgba(16,185,129,0.12); color: #10b981; border: 1px solid rgba(16,185,129,0.25)'
                    : 'background: rgba(239,68,68,0.12); color: #ef4444; border: 1px solid rgba(239,68,68,0.25)'">
                  {{ p.side }}
                </span>
              </td>
              <td class="py-3 text-right" style="color: var(--text-secondary)">${{ fmt(p.avg_price) }}</td>
              <td class="py-3 text-right font-bold"
                :style="p.pnl >= 0 ? 'color: #10b981' : 'color: #ef4444'">
                {{ p.pnl >= 0 ? '+' : '' }}${{ fmt(p.pnl) }}
              </td>
            </tr>
            <tr v-if="!loading && positions.length === 0">
              <td colspan="4" class="py-8 text-center text-sm" style="color: var(--text-muted)">No open positions</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Pending limit orders -->
      <div class="glass p-5">
        <div class="flex items-center justify-between mb-4">
          <p class="text-xs uppercase tracking-widest font-medium" style="color: var(--text-label)">Limit Orders</p>
          <span class="text-xs px-2 py-0.5 rounded-full font-medium"
            style="background: rgba(234,179,8,0.12); color: #eab308; border: 1px solid rgba(234,179,8,0.25)">
            {{ pending.length }} pending
          </span>
        </div>
        <table class="w-full text-sm">
          <thead>
            <tr class="text-xs uppercase border-b font-medium" style="color: var(--text-muted); border-color: var(--divider)">
              <th class="text-left pb-2">Pair</th>
              <th class="text-left pb-2">Side</th>
              <th class="text-right pb-2">Size</th>
              <th class="text-right pb-2">Margin</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="o in pending" :key="o.pair + o.side"
              class="border-b transition-colors duration-150"
              style="border-color: var(--divider)"
              @mouseenter="e => e.currentTarget.style.background='var(--row-hover)'"
              @mouseleave="e => e.currentTarget.style.background='transparent'">
              <td class="py-3 font-semibold" style="color: var(--text-primary)">{{ o.pair }}</td>
              <td class="py-3">
                <span class="px-2 py-0.5 rounded text-xs font-bold"
                  :style="o.side === 'BUY'
                    ? 'background: rgba(16,185,129,0.12); color: #10b981; border: 1px solid rgba(16,185,129,0.25)'
                    : 'background: rgba(239,68,68,0.12); color: #ef4444; border: 1px solid rgba(239,68,68,0.25)'">
                  {{ o.side }}
                </span>
              </td>
              <td class="py-3 text-right" style="color: var(--text-secondary)">
                {{ fmt(o.size) }}
                <span class="text-xs ml-1" style="color: var(--text-muted)">{{ o.leverage }}x</span>
              </td>
              <td class="py-3 text-right font-medium" style="color: var(--text-secondary)">
                ${{ fmt(o.locked_order_margin) }}
              </td>
            </tr>
            <tr v-if="!loading && pending.length === 0">
              <td colspan="4" class="py-8 text-center text-sm" style="color: var(--text-muted)">No pending limit orders</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 7-day PnL bars -->
      <div class="glass p-5">
        <p class="text-xs uppercase tracking-widest font-medium mb-5" style="color: var(--text-label)">7-Day Realised PnL</p>
        <div v-if="pnlBars.length" class="flex items-end gap-2 h-36 pt-2">
          <div v-for="d in pnlBars" :key="d.day"
            class="flex-1 flex flex-col items-center justify-end gap-1.5 group cursor-default">
            <span class="text-xs font-semibold opacity-0 group-hover:opacity-100 transition-opacity"
              :style="d.net >= 0 ? 'color: #10b981' : 'color: #ef4444'">
              ${{ fmt(d.net) }}
            </span>
            <div class="w-full rounded-t-md transition-all duration-300"
              :style="`
                height: ${maxBar ? Math.abs(d.net) / maxBar * 80 : 0}%;
                min-height: 4px;
                background: ${d.net >= 0
                  ? 'linear-gradient(to top, rgba(16,185,129,0.4), rgba(16,185,129,0.85))'
                  : 'linear-gradient(to top, rgba(239,68,68,0.4), rgba(239,68,68,0.85))'};
                box-shadow: ${d.net >= 0
                  ? '0 -2px 10px rgba(16,185,129,0.25)'
                  : '0 -2px 10px rgba(239,68,68,0.25)'}
              `">
            </div>
            <span class="text-xs font-medium" style="color: var(--text-muted)">{{ shortDay(d.day) }}</span>
          </div>
        </div>
        <div v-else class="flex items-center justify-center h-36 text-sm" style="color: var(--text-muted)">
          No trade history yet
        </div>
        <div class="mt-4 pt-3 border-t flex items-center justify-between" style="border-color: var(--divider)">
          <span class="text-xs" style="color: var(--text-label)">7-day total</span>
          <span class="text-sm font-bold" :style="totalPnl >= 0 ? 'color: #10b981' : 'color: #ef4444'">
            {{ totalPnl >= 0 ? '+' : '' }}${{ fmt(totalPnl) }}
          </span>
        </div>
      </div>

    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import axios from 'axios'
import { createChart } from 'lightweight-charts'

// ── State ─────────────────────────────────────────────────────────────────────
const loading   = ref(true)
const summary   = ref({
  spot_balance: 0, futures_balance: 0, available_margin: 0,
  used_margin: 0, unrealised_pnl: 0, active_positions: 0,
})
const positions    = ref([])
const pending      = ref([])
const pnlBars      = ref([])
const chartEl      = ref(null)
const chartHasData = ref(false)

// Chart range state
const chartPreset = ref('1D')
const chartFrom   = ref('')
const chartTo     = ref('')
let allHistory    = []   // full fetched history, filtered client-side

const presets = [
  { key: '4H',  label: '4H'   },
  { key: '1D',  label: '1D'   },
  { key: '1W',  label: '1W'   },
  { key: '1M',  label: '1M'   },
  { key: '3M',  label: '3M'   },
  { key: '1Y',  label: '1Y'   },
  { key: 'ALL', label: 'All'  },
]

let chart = null
let areaSeries = null

// ── Helpers ───────────────────────────────────────────────────────────────────
function fmt(n) {
  return Number(n ?? 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function shortDay(isoDate) {
  return new Date(isoDate).toLocaleDateString('en-US', { weekday: 'short' })
}

const maxBar   = computed(() => Math.max(...pnlBars.value.map(d => Math.abs(d.net)), 1))
const totalPnl = computed(() => pnlBars.value.reduce((a, b) => a + b.net, 0))

// ── Stat cards ────────────────────────────────────────────────────────────────
const stats = computed(() => [
  {
    label: 'Total Balance',
    value: `$${fmt((summary.value.spot_balance || 0) + (summary.value.futures_balance || 0))}`,
    change: `Spot $${fmt(summary.value.spot_balance)} · Futures $${fmt(summary.value.futures_balance)}`,
    valueColor: 'var(--text-primary)', changeColor: 'var(--text-muted)',
    accentColor: 'rgba(59,130,246,0.6)', glow: false,
  },
  {
    label: 'Available Margin',
    value: `$${fmt(summary.value.available_margin)}`,
    change: summary.value.spot_balance
      ? `${((summary.value.available_margin / summary.value.spot_balance) * 100).toFixed(1)}% free`
      : '—',
    valueColor: 'var(--text-primary)', changeColor: 'var(--text-muted)',
    accentColor: 'rgba(139,92,246,0.6)', glow: false,
  },
  {
    label: 'Unrealised PnL',
    value: `${summary.value.unrealised_pnl >= 0 ? '+' : ''}$${fmt(summary.value.unrealised_pnl)}`,
    change: 'across open positions',
    valueColor: summary.value.unrealised_pnl >= 0 ? '#10b981' : '#ef4444',
    changeColor: summary.value.unrealised_pnl >= 0 ? '#10b981' : '#ef4444',
    accentColor: 'rgba(16,185,129,0.8)',
    glow: true, glowColor: summary.value.unrealised_pnl >= 0 ? 'rgba(16,185,129,0.07)' : 'rgba(239,68,68,0.07)',
  },
  {
    label: 'Used Margin',
    value: `$${fmt(summary.value.used_margin)}`,
    change: `${summary.value.active_positions} active`,
    valueColor: 'var(--text-primary)', changeColor: 'var(--text-muted)',
    accentColor: 'rgba(6,182,212,0.6)', glow: false,
  },
])

// ── Chart ─────────────────────────────────────────────────────────────────────
function initChart() {
  if (!chartEl.value || chart) return
  const isDark = !document.documentElement.classList.contains('light')
  chart = createChart(chartEl.value, {
    width: chartEl.value.clientWidth,
    height: 260,
    layout: {
      background: { color: 'transparent' },
      textColor: isDark ? '#94a3b8' : '#64748b',
    },
    grid: {
      vertLines: { color: isDark ? 'rgba(255,255,255,0.04)' : 'rgba(0,0,0,0.04)' },
      horzLines: { color: isDark ? 'rgba(255,255,255,0.04)' : 'rgba(0,0,0,0.04)' },
    },
    crosshair: { mode: 1 },
    rightPriceScale: { borderColor: 'transparent' },
    timeScale: { borderColor: 'transparent', timeVisible: true, secondsVisible: false },
    handleScroll: true,
    handleScale: true,
  })
  areaSeries = chart.addAreaSeries({
    lineColor: '#3b82f6',
    topColor: 'rgba(59,130,246,0.25)',
    bottomColor: 'rgba(59,130,246,0.02)',
    lineWidth: 2,
    priceFormat: { type: 'price', precision: 2, minMove: 0.01 },
  })

  const ro = new ResizeObserver(() => {
    if (chartEl.value && chart) chart.applyOptions({ width: chartEl.value.clientWidth })
  })
  ro.observe(chartEl.value)
}

function presetCutoff(key) {
  if (key === 'ALL') return null
  if (key === '4H') {
    return new Date(Date.now() - 4 * 60 * 60 * 1000)
  }
  if (key === '1D') {
    // Start of today (local midnight)
    const d = new Date()
    d.setHours(0, 0, 0, 0)
    return d
  }
  const offsets = { '1W': 7, '1M': 30, '3M': 90, '1Y': 365 }
  const d = new Date()
  d.setDate(d.getDate() - offsets[key])
  return d
}

function applyChartFilter() {
  if (!areaSeries || !chart) return

  let rows = [...allHistory]

  if (chartPreset.value !== 'ALL' && !chartFrom.value) {
    const cutoff = presetCutoff(chartPreset.value)
    if (cutoff) rows = rows.filter(r => new Date(r.snapshot_at) >= cutoff)
  } else if (chartFrom.value || chartTo.value) {
    if (chartFrom.value) rows = rows.filter(r => r.snapshot_at >= chartFrom.value)
    if (chartTo.value)   rows = rows.filter(r => r.snapshot_at <= chartTo.value + 'T23:59:59')
  }

  // History arrives newest-first; sort oldest → newest for the chart
  const points = rows
    .slice()
    .sort((a, b) => new Date(a.snapshot_at) - new Date(b.snapshot_at))
    .map(r => ({
      time:  Math.floor(new Date(r.snapshot_at).getTime() / 1000),
      value: Number(r.spot_usdt_balance ?? 0) + Number(r.futures_balance ?? 0),
    }))
    .filter((p, i, arr) => i === 0 || p.time > arr[i - 1].time)

  chartHasData.value = points.length > 0
  areaSeries.setData(points)
  if (points.length) chart.timeScale().fitContent()
}

function setPreset(key) {
  chartPreset.value = key
  chartFrom.value   = ''
  chartTo.value     = ''
  applyChartFilter()
}

function setCustomRange() {
  chartPreset.value = ''   // deselect preset buttons
  applyChartFilter()
}

function updateChart(historyRows) {
  allHistory = historyRows
  applyChartFilter()
}

// ── Fetch ─────────────────────────────────────────────────────────────────────
async function fetchAll() {
  try {
    const [s, p, lo, pnl, hist] = await Promise.all([
      axios.get('/api/portfolio/summary'),
      axios.get('/api/positions'),
      axios.get('/api/limit-orders'),
      axios.get('/api/pnl/daily?days=7'),
      axios.get('/api/portfolio/history?limit=100000'),
    ])
    summary.value   = s.data
    positions.value = p.data.active ?? []
    pending.value   = lo.data
    pnlBars.value   = pnl.data
    updateChart(hist.data)
  } catch (e) {
    console.error('Dashboard fetch error:', e)
  } finally {
    loading.value = false
  }
}

let interval
onMounted(() => {
  initChart()
  fetchAll()
  interval = setInterval(fetchAll, 30_000)
})
onUnmounted(() => {
  clearInterval(interval)
  if (chart) { chart.remove(); chart = null }
})
</script>
