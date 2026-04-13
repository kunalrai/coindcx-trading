<template>
  <div class="flex h-full gap-0 overflow-hidden" style="height: calc(100vh - 57px - 48px)">

    <!-- ── Left sidebar: symbols with limit orders ── -->
    <aside
      class="flex flex-col flex-shrink-0 w-52 border-r overflow-y-auto"
      :style="`background: var(--sidebar-bg); border-color: var(--divider)`"
    >
      <div class="px-3 py-3 border-b flex items-center justify-between"
        :style="`border-color: var(--divider)`">
        <span class="text-xs font-semibold uppercase tracking-widest" :style="`color: var(--text-muted)`">
          Limit Orders
        </span>
        <!-- live indicator -->
        <span v-if="wsConnected" class="flex items-center gap-1 text-xs" style="color: #34d399">
          <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"
            style="box-shadow: 0 0 5px #34d399"></span>
          LIVE
        </span>
        <span v-else class="text-xs" style="color: #f59e0b">●&nbsp;WS…</span>
      </div>

      <div v-if="loading" class="flex-1 flex items-center justify-center">
        <span class="text-xs animate-pulse" :style="`color: var(--text-muted)`">Loading…</span>
      </div>

      <div v-else-if="!orders.length" class="flex-1 flex items-center justify-center p-4 text-center">
        <span class="text-xs" :style="`color: var(--text-muted)`">No open limit orders</span>
      </div>

      <div v-else class="py-2 space-y-0.5 px-2">
        <button
          v-for="order in orders"
          :key="order.pair + order.side"
          @click="selectOrder(order)"
          class="w-full text-left px-3 py-2.5 rounded-lg transition-all duration-150"
          :class="selectedOrder?.pair === order.pair && selectedOrder?.side === order.side
            ? 'active-order'
            : 'hover-order'"
        >
          <div class="flex items-center justify-between gap-2">
            <span class="font-medium text-xs truncate" :style="`color: var(--text-primary)`">
              {{ formatPair(order.pair) }}
            </span>
            <span class="text-xs px-1.5 py-0.5 rounded font-semibold flex-shrink-0"
              :class="order.side === 'BUY' ? 'badge-buy' : 'badge-sell'">
              {{ order.side }}
            </span>
          </div>
          <div class="mt-1 text-xs" :style="`color: var(--text-muted)`">
            Qty: {{ order.size }}
          </div>
          <div v-if="order.price" class="mt-0.5 text-xs font-mono" style="color: #3b82f6">
            @ {{ fmtPrice(order.price) }}
          </div>
          <!-- live last price from WS -->
          <div v-if="livePrices[pairToSymbol(order.pair)]" class="mt-0.5 text-xs font-mono"
            :style="`color: var(--text-secondary)`">
            Now: {{ fmtPrice(livePrices[pairToSymbol(order.pair)]) }}
          </div>
        </button>
      </div>
    </aside>

    <!-- ── Main chart area ── -->
    <div class="flex-1 flex flex-col overflow-hidden">

      <!-- Header bar -->
      <div class="flex items-center gap-4 px-4 py-2 border-b flex-shrink-0"
        :style="`background: var(--glass-bg); border-color: var(--divider)`">

        <div v-if="selectedOrder" class="flex items-center gap-3">
          <span class="font-semibold text-sm" :style="`color: var(--text-primary)`">
            {{ formatPair(selectedOrder.pair) }}
          </span>
          <span class="text-xs px-2 py-0.5 rounded font-semibold"
            :class="selectedOrder.side === 'BUY' ? 'badge-buy' : 'badge-sell'">
            {{ selectedOrder.side }}
          </span>
          <div v-if="selectedOrder.price" class="flex items-center gap-3 text-xs">
            <span style="color: #3b82f6">Limit: {{ fmtPrice(selectedOrder.price) }}</span>
            <span v-if="selectedOrder.take_profit_price" style="color: #10b981">TP: {{ fmtPrice(selectedOrder.take_profit_price) }}</span>
            <span v-if="selectedOrder.stop_loss_price" style="color: #ef4444">SL: {{ fmtPrice(selectedOrder.stop_loss_price) }}</span>
          </div>
          <!-- live price in header -->
          <span v-if="currentLivePrice" class="text-xs font-mono font-semibold" :style="`color: var(--text-primary)`">
            {{ fmtPrice(currentLivePrice) }}
          </span>
        </div>
        <div v-else class="text-xs" :style="`color: var(--text-muted)`">
          Select a symbol from the sidebar
        </div>

        <!-- Timeframe -->
        <div class="ml-auto flex items-center gap-1">
          <button
            v-for="tf in timeframes"
            :key="tf.value"
            @click="setTimeframe(tf.value)"
            class="px-2 py-1 rounded text-xs font-medium transition-all duration-150"
            :class="interval === tf.value ? 'tf-active' : 'tf-inactive'"
          >{{ tf.label }}</button>
        </div>
      </div>

      <!-- Chart -->
      <div class="flex-1 relative overflow-hidden">
        <div ref="chartEl" class="absolute inset-0"></div>
        <div v-if="chartLoading" class="absolute inset-0 flex items-center justify-center">
          <span class="text-xs animate-pulse" :style="`color: var(--text-muted)`">Loading candles…</span>
        </div>
        <div v-if="!selectedOrder && !chartLoading" class="absolute inset-0 flex items-center justify-center">
          <span class="text-sm" :style="`color: var(--text-muted)`">← Select a symbol to view chart</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import axios from 'axios'
import { createChart } from 'lightweight-charts'

// ── State ─────────────────────────────────────────────────────────────────────
const orders        = ref([])
const selectedOrder = ref(null)
const loading       = ref(true)
const chartLoading  = ref(false)
const interval      = ref(localStorage.getItem('trading_interval') || '1h')
const chartEl       = ref(null)
const wsConnected   = ref(false)
const livePrices    = ref({})   // symbol (lowercase) → last close price

const currentLivePrice = computed(() => {
  if (!selectedOrder.value) return null
  return livePrices.value[pairToSymbol(selectedOrder.value.pair)] ?? null
})

const timeframes = [
  { label: '5m',  value: '5m' },
  { label: '15m', value: '15m' },
  { label: '1h',  value: '1h' },
  { label: '4h',  value: '4h' },
  { label: '1d',  value: '1d' },
  { label: '1W',  value: '1w' },
  { label: '1M',  value: '1M' },
]

// ── Chart ─────────────────────────────────────────────────────────────────────
let chart          = null
let candleSeries   = null
let volumeSeries   = null
let ema9Series     = null
let ema15Series    = null
let priceLines     = []
let resizeObserver = null
let candleBuffer   = []   // rolling candle history for EMA recalc

function getChartColors() {
  const isDark = !document.documentElement.classList.contains('light')
  return {
    background: isDark ? '#0f1117' : '#ffffff',
    text:       isDark ? '#94a3b8' : '#374151',
    grid:       isDark ? 'rgba(148,163,184,0.06)' : 'rgba(0,0,0,0.06)',
    border:     isDark ? 'rgba(148,163,184,0.12)' : 'rgba(0,0,0,0.12)',
    up:   '#10b981',
    down: '#ef4444',
  }
}

function initChart() {
  if (!chartEl.value) return
  const c = getChartColors()
  chart = createChart(chartEl.value, {
    layout:          { background: { color: c.background }, textColor: c.text },
    grid:            { vertLines: { color: c.grid }, horzLines: { color: c.grid } },
    timeScale:       { borderColor: c.border, timeVisible: true, secondsVisible: false },
    rightPriceScale: { borderColor: c.border },
    crosshair:       { mode: 1 },
    width:  chartEl.value.clientWidth,
    height: chartEl.value.clientHeight,
  })

  candleSeries = chart.addCandlestickSeries({
    upColor:         c.up,
    downColor:       c.down,
    borderUpColor:   c.up,
    borderDownColor: c.down,
    wickUpColor:     c.up,
    wickDownColor:   c.down,
  })

  // EMA lines
  ema9Series = chart.addLineSeries({
    color:     '#f59e0b',
    lineWidth: 1,
    priceLineVisible: false,
    lastValueVisible: true,
    title: 'EMA9',
  })
  ema15Series = chart.addLineSeries({
    color:     '#a78bfa',
    lineWidth: 1,
    priceLineVisible: false,
    lastValueVisible: true,
    title: 'EMA15',
  })

  // Volume histogram on its own price scale so it doesn't overlap candles
  volumeSeries = chart.addHistogramSeries({
    priceFormat:     { type: 'volume' },
    priceScaleId:    'volume',
  })
  chart.priceScale('volume').applyOptions({
    scaleMargins: { top: 0.80, bottom: 0 },  // occupies bottom 20% of chart
  })

  resizeObserver = new ResizeObserver(() => {
    if (chart && chartEl.value) {
      chart.applyOptions({
        width:  chartEl.value.clientWidth,
        height: chartEl.value.clientHeight,
      })
    }
  })
  resizeObserver.observe(chartEl.value)
}

function destroyChart() {
  if (resizeObserver) { resizeObserver.disconnect(); resizeObserver = null }
  if (chart)          { chart.remove(); chart = null }
  candleSeries = null
  volumeSeries = null
  ema9Series   = null
  ema15Series  = null
  priceLines   = []
  candleBuffer = []
}

// ── EMA calculation ───────────────────────────────────────────────────────────
function calcEma(candles, period) {
  const k = 2 / (period + 1)
  const result = []
  let ema = null
  for (const c of candles) {
    if (ema === null) {
      ema = c.close
    } else {
      ema = c.close * k + ema * (1 - k)
    }
    result.push({ time: c.time, value: ema })
  }
  return result
}

function clearPriceLines() {
  priceLines.forEach(pl => { try { candleSeries.removePriceLine(pl) } catch {} })
  priceLines = []
}

function addPriceLines(order) {
  clearPriceLines()
  if (!candleSeries) return
  const defs = [
    { key: 'price',             color: '#3b82f6', title: 'Limit' },
    { key: 'take_profit_price', color: '#10b981', title: 'TP'    },
    { key: 'stop_loss_price',   color: '#ef4444', title: 'SL'    },
  ]
  for (const { key, color, title } of defs) {
    if (order[key]) {
      priceLines.push(candleSeries.createPriceLine({
        price:  parseFloat(order[key]),
        color,
        lineWidth: 1,
        lineStyle: 2,   // dashed
        axisLabelVisible: true,
        title,
      }))
    }
  }
}

// ── CoinDCX candlestick WebSocket (via backend /ws/candles) ──────────────────
// Channel format: {pair}_{interval}  e.g.  B-ETH_USDT_1h
let klineWs          = null
let currentChannel   = null
let wsReconnectTimer = null

function pairToChannel(pair, tf) {
  // B-ETH_USDT + 1h → B-ETH_USDT_1h
  return `${pair}_${tf}`
}

function connectKlineWs() {
  if (!selectedOrder.value) return
  disconnectKlineWs()

  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  const url   = `${proto}://${location.host}/ws/candles`

  klineWs = new WebSocket(url)

  klineWs.onopen = () => {
    wsConnected.value = true
    const channel = pairToChannel(selectedOrder.value.pair, interval.value)
    currentChannel = channel
    klineWs.send(JSON.stringify({ action: 'subscribe', channel }))
  }

  klineWs.onmessage = (evt) => {
    try {
      const msg = JSON.parse(evt.data)
      if (msg.type !== 'candlestick' && msg.type !== 'snapshot') return
      if (msg.channel !== currentChannel) return

      const d = msg.data
      // CoinDCX fields: open_time (seconds), open, high, low, close, volume, quote_volume
      const time  = parseInt(d.open_time)
      const open  = parseFloat(d.open)
      const close = parseFloat(d.close)
      const bar   = { time, open, high: parseFloat(d.high), low: parseFloat(d.low), close }

      // Update live price in sidebar
      livePrices.value = { ...livePrices.value, [selectedOrder.value.pair]: close }

      if (candleSeries) {
        candleSeries.update(bar)
        volumeSeries.update({
          time,
          value: parseFloat(d.volume),
          color: close >= open ? 'rgba(16,185,129,0.4)' : 'rgba(239,68,68,0.4)',
        })

        // Maintain candle buffer for EMA
        if (candleBuffer.length && candleBuffer[candleBuffer.length - 1].time === time) {
          candleBuffer[candleBuffer.length - 1] = { ...bar, volume: parseFloat(d.volume) }
        } else {
          candleBuffer.push({ ...bar, volume: parseFloat(d.volume) })
        }

        const ema9  = calcEma(candleBuffer, 9)
        const ema15 = calcEma(candleBuffer, 15)
        if (ema9.length)  ema9Series.update(ema9[ema9.length - 1])
        if (ema15.length) ema15Series.update(ema15[ema15.length - 1])
      }
    } catch {}
  }

  klineWs.onerror = () => { wsConnected.value = false }

  klineWs.onclose = () => {
    wsConnected.value = false
    if (currentChannel) {
      wsReconnectTimer = setTimeout(connectKlineWs, 3000)
    }
  }
}

function disconnectKlineWs() {
  clearTimeout(wsReconnectTimer)
  currentChannel = null
  if (klineWs) {
    klineWs.onclose = null
    klineWs.close()
    klineWs = null
  }
  wsConnected.value = false
}

// pair field used in sidebar live price display
function pairToSymbol(pair) { return pair }

// ── Orders polling (limit orders refresh every 30s) ───────────────────────────
let ordersTimer = null

async function fetchOrders() {
  try {
    const res = await axios.get('/api/limit-orders')
    const prev = selectedOrder.value
    orders.value = res.data
    // Keep selectedOrder in sync if it still exists
    if (prev) {
      const refreshed = orders.value.find(o => o.pair === prev.pair && o.side === prev.side)
      if (refreshed) {
        selectedOrder.value = refreshed
        addPriceLines(refreshed)   // refresh price lines if TP/SL changed
      }
    } else if (orders.value.length) {
      selectOrder(orders.value[0])
    }
  } catch (e) {
    console.error('Failed to fetch limit orders', e)
  } finally {
    loading.value = false
  }
}

// ── Candles (historical seed) ─────────────────────────────────────────────────
async function fetchCandles() {
  if (!selectedOrder.value) return
  chartLoading.value = true
  try {
    const res = await axios.get(`/api/candles/${selectedOrder.value.pair}`, {
      params: { interval: interval.value, limit: 500 }
    })
    if (candleSeries) {
      candleBuffer = [...res.data]
      candleSeries.setData(res.data)
      volumeSeries.setData(res.data.map(k => ({
        time:  k.time,
        value: k.volume,
        color: k.close >= k.open ? 'rgba(16,185,129,0.4)' : 'rgba(239,68,68,0.4)',
      })))
      ema9Series.setData(calcEma(res.data, 9))
      ema15Series.setData(calcEma(res.data, 15))
      // Show last ~100 candles by default instead of fitting all 500
      const total = res.data.length
      chart.timeScale().setVisibleLogicalRange({ from: total - 100, to: total + 2 })
      addPriceLines(selectedOrder.value)
    }
  } catch (e) {
    console.error('Failed to fetch candles', e)
  } finally {
    chartLoading.value = false
  }
}

// ── Selection / timeframe ─────────────────────────────────────────────────────
function selectOrder(order) {
  selectedOrder.value = order
  fetchCandles().then(() => connectKlineWs())
}

function setTimeframe(tf) {
  interval.value = tf
  localStorage.setItem('trading_interval', tf)
  fetchCandles().then(() => connectKlineWs())
}

// ── Helpers ───────────────────────────────────────────────────────────────────
function formatPair(pair) {
  return pair.replace('B-', '').replace('_', '/')
}

function fmtPrice(v) {
  const n = parseFloat(v)
  if (isNaN(n)) return '—'
  return n >= 1000
    ? n.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
    : n.toPrecision(6)
}

// ── Lifecycle ─────────────────────────────────────────────────────────────────
onMounted(async () => {
  await nextTick()
  initChart()
  await fetchOrders()
  // Poll limit orders every 30s
  ordersTimer = setInterval(fetchOrders, 30_000)
})

onUnmounted(() => {
  clearInterval(ordersTimer)
  disconnectKlineWs()
  destroyChart()
})
</script>

<style scoped>
.active-order {
  background: rgba(59,130,246,0.15);
  border: 1px solid rgba(59,130,246,0.3);
}
.hover-order {
  border: 1px solid transparent;
}
.hover-order:hover {
  background: var(--glass-bg);
  border-color: var(--glass-border);
}
.badge-buy {
  background: rgba(16,185,129,0.15);
  color: #10b981;
  border: 1px solid rgba(16,185,129,0.3);
}
.badge-sell {
  background: rgba(239,68,68,0.15);
  color: #ef4444;
  border: 1px solid rgba(239,68,68,0.3);
}
.tf-active {
  background: rgba(59,130,246,0.2);
  color: #3b82f6;
  border: 1px solid rgba(59,130,246,0.4);
}
.tf-inactive {
  background: var(--glass-bg);
  color: var(--text-muted);
  border: 1px solid var(--glass-border);
}
.tf-inactive:hover {
  color: var(--text-secondary);
}
</style>
