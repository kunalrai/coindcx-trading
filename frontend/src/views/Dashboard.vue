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
          <div class="flex items-baseline gap-3 flex-wrap">
            <p class="text-3xl font-bold tracking-tight" style="color: var(--text-primary)">
              ${{ fmt((summary.spot_balance || 0) + (summary.futures_balance || 0)) }}
            </p>
            <span v-if="chartPctChange !== null"
              class="text-sm font-semibold px-2 py-0.5 rounded-md"
              :style="chartTrend === 'up'
                ? 'background: rgba(16,185,129,0.12); color: #10b981; border: 1px solid rgba(16,185,129,0.25)'
                : chartTrend === 'down'
                  ? 'background: rgba(239,68,68,0.12); color: #ef4444; border: 1px solid rgba(239,68,68,0.25)'
                  : 'background: rgba(148,163,184,0.1); color: #94a3b8; border: 1px solid rgba(148,163,184,0.2)'">
              {{ chartPctChange >= 0 ? '▲' : '▼' }} {{ Math.abs(chartPctChange).toFixed(2) }}%
            </span>
            <span class="text-sm font-medium"
              :style="summary.unrealised_pnl >= 0 ? 'color: #10b981' : 'color: #ef4444'">
              {{ summary.unrealised_pnl >= 0 ? '+' : '' }}${{ fmt(summary.unrealised_pnl) }} unrealised
            </span>
          </div>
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

      <div class="relative" style="height: 260px">
        <div ref="chartEl" style="height: 260px">
          <div v-if="loading" class="flex items-center justify-center h-full text-sm" style="color: var(--text-muted)">
            Loading…
          </div>
          <div v-else-if="!chartHasData" class="flex items-center justify-center h-full text-sm" style="color: var(--text-muted)">
            No data for selected range
          </div>
        </div>
        <!-- Crosshair tooltip -->
        <transition name="fade">
          <div v-if="tooltipVal !== null"
            class="absolute top-2 left-3 pointer-events-none px-3 py-2 rounded-lg text-xs font-medium"
            style="background: rgba(15,23,42,0.85); border: 1px solid rgba(255,255,255,0.08); backdrop-filter: blur(8px)">
            <span style="color: var(--text-muted)">{{ tooltipTime }}</span>
            <span class="ml-3 text-sm font-bold" style="color: var(--text-primary)">${{ fmt(tooltipVal) }}</span>
          </div>
        </transition>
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
const chartTrend   = ref('flat')   // 'up' | 'down' | 'flat'
const chartPctChange = ref(null)   // e.g. +2.34 or -1.10
const tooltipVal   = ref(null)
const tooltipTime  = ref(null)

function trendColors(trend) {
  if (trend === 'up')   return { line: '#10b981', top: 'rgba(16,185,129,0.22)', bottom: 'rgba(16,185,129,0.01)' }
  if (trend === 'down') return { line: '#ef4444', top: 'rgba(239,68,68,0.22)',  bottom: 'rgba(239,68,68,0.01)'  }
  return                       { line: '#3b82f6', top: 'rgba(59,130,246,0.22)', bottom: 'rgba(59,130,246,0.01)' }
}

function initChart() {
  if (!chartEl.value || chart) return
  const isDark = !document.documentElement.classList.contains('light')
  const c = trendColors(chartTrend.value)
  chart = createChart(chartEl.value, {
    width: chartEl.value.clientWidth,
    height: 260,
    layout: {
      background: { color: 'transparent' },
      textColor: isDark ? '#94a3b8' : '#64748b',
      fontSize: 11,
    },
    grid: {
      vertLines: { color: isDark ? 'rgba(255,255,255,0.03)' : 'rgba(0,0,0,0.03)' },
      horzLines: { color: isDark ? 'rgba(255,255,255,0.05)' : 'rgba(0,0,0,0.05)' },
    },
    crosshair: {
      mode: 1,
      vertLine: { color: 'rgba(148,163,184,0.4)', labelBackgroundColor: '#1e293b' },
      horzLine: { color: 'rgba(148,163,184,0.4)', labelBackgroundColor: '#1e293b' },
    },
    rightPriceScale: {
      borderColor: 'transparent',
      scaleMargins: { top: 0.1, bottom: 0.1 },
    },
    timeScale: { borderColor: 'transparent', timeVisible: true, secondsVisible: false },
    handleScroll: true,
    handleScale: true,
  })
  areaSeries = chart.addAreaSeries({
    lineColor: c.line,
    topColor: c.top,
    bottomColor: c.bottom,
    lineWidth: 2,
    priceFormat: { type: 'price', precision: 2, minMove: 0.01 },
    crosshairMarkerVisible: true,
    crosshairMarkerRadius: 5,
    crosshairMarkerBorderColor: '#ffffff30',
    crosshairMarkerBackgroundColor: c.line,
    lastValueVisible: true,
    priceLineVisible: true,
    priceLineColor: c.line,
    priceLineWidth: 1,
    priceLineStyle: 2,  // dashed
  })

  // Crosshair tooltip
  chart.subscribeCrosshairMove(param => {
    if (param.point && param.seriesData && areaSeries) {
      const d = param.seriesData.get(areaSeries)
      if (d) {
        tooltipVal.value  = d.value
        tooltipTime.value = param.time
          ? new Date(param.time * 1000).toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
          : null
        return
      }
    }
    tooltipVal.value  = null
    tooltipTime.value = null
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
  let points = rows
    .slice()
    .sort((a, b) => new Date(a.snapshot_at) - new Date(b.snapshot_at))
    .map(r => ({
      time:  Math.floor(new Date(r.snapshot_at).getTime() / 1000),
      // total = spot (free+locked) + futures — spot_usdt_locked covers historical rows
      // recorded before the locked-balance fix was deployed
      value: Number(r.spot_usdt_balance ?? 0)
           + Number(r.spot_usdt_locked  ?? 0)
           + Number(r.futures_balance   ?? 0),
    }))
    .filter((p, i, arr) => i === 0 || p.time > arr[i - 1].time)

  // Thin data points based on preset for cleaner x-axis granularity
  // Map presets to desired minimum interval between points (seconds)
  const intervalMap = {
    '4H':  600,      // ~10 min intervals for 4H view
    '1D':  3600,     // 1 hour intervals for daily
    '1W':  21600,    // 6 hour intervals for weekly
    '1M':  86400,    // 1 day intervals for monthly
    '3M':  86400,    // 1 day intervals for quarterly
    '1Y':  259200,   // 3 day intervals for yearly
    'ALL': 604800,   // 1 week intervals for all-time
  }
  const minInterval = intervalMap[chartPreset.value] || 3600

  if (minInterval > 600) {  // Only thin if interval > 10 min
    points = points.filter((p, i, arr) => i === 0 || i === arr.length - 1 || p.time - arr[i - 1].time >= minInterval)
  }

  chartHasData.value = points.length > 0

  // Determine trend and % change
  if (points.length >= 2) {
    const first = points[0].value
    const last  = points[points.length - 1].value
    const pct   = first > 0 ? ((last - first) / first) * 100 : 0
    chartPctChange.value = pct
    chartTrend.value = pct > 0.001 ? 'up' : pct < -0.001 ? 'down' : 'flat'
  } else {
    chartTrend.value     = 'flat'
    chartPctChange.value = null
  }

  // Recolor series based on trend
  const c = trendColors(chartTrend.value)
  areaSeries.applyOptions({
    lineColor: c.line,
    topColor:  c.top,
    bottomColor: c.bottom,
    crosshairMarkerBackgroundColor: c.line,
    priceLineColor: c.line,
  })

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

<style scoped>
.fade-enter-active, .fade-leave-active { transition: opacity 0.15s ease; }
.fade-enter-from, .fade-leave-to       { opacity: 0; }
</style>
