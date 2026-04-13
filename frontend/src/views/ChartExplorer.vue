<template>
  <div class="bg-white rounded-xl border border-gray-200 shadow-sm p-4">
    <div class="flex items-center gap-3 mb-4">
      <select v-model="symbol" class="text-sm border border-gray-200 rounded-lg px-3 py-1.5 focus:outline-none focus:border-blue-400">
        <option v-for="s in symbols" :key="s" :value="s">{{ s }}</option>
      </select>
      <div class="flex gap-1">
        <button v-for="tf in timeframes" :key="tf"
          @click="interval = tf"
          class="px-3 py-1.5 rounded-lg text-xs transition-colors"
          :class="interval === tf ? 'bg-blue-600 text-white' : 'text-gray-500 hover:bg-gray-100'">
          {{ tf }}
        </button>
      </div>
    </div>
    <div ref="chartEl" style="height:420px"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import { createChart } from 'lightweight-charts'

const symbol    = ref('BTCUSDT')
const interval  = ref('1h')
const chartEl   = ref(null)
const symbols   = ['BTCUSDT','ETHUSDT','SOLUSDT','BNBUSDT']
const timeframes= ['5m','15m','1h','4h','1d']

let chart  = null
let series = null
let ws     = null

// CoinDCX channel format: BTCUSDT + 1h → B-BTC_USDT_1h
const symbolMap = {
  BTCUSDT: 'B-BTC_USDT',
  ETHUSDT: 'B-ETH_USDT',
  SOLUSDT: 'B-SOL_USDT',
  BNBUSDT: 'B-BNB_USDT',
}

function toChannel(sym, tf) {
  return `${symbolMap[sym] || sym}_${tf}`
}

function genCandles(base, count) {
  let price = base
  const now = Math.floor(Date.now() / 1000)
  const intervalSeconds = { '5m': 300, '15m': 900, '1h': 3600, '4h': 14400, '1d': 86400 }
  const step = intervalSeconds[interval.value] || 3600
  return Array.from({ length: count }, (_, i) => {
    const open  = price
    const close = open + (Math.random() - 0.48) * open * 0.022
    const high  = Math.max(open, close) + Math.random() * open * 0.008
    const low   = Math.min(open, close) - Math.random() * open * 0.008
    price = close
    return { time: now - (count - i) * step, open, high, low, close }
  })
}

const basePrices = { BTCUSDT: 83241, ETHUSDT: 3142, SOLUSDT: 142, BNBUSDT: 598 }

function initChart() {
  if (chart) { chart.remove(); chart = null }
  chart = createChart(chartEl.value, {
    width: chartEl.value.clientWidth,
    height: 420,
    layout: { background: { color: '#fff' }, textColor: '#374151' },
    grid: { vertLines: { color: '#f3f4f6' }, horzLines: { color: '#f3f4f6' } },
    timeScale: { borderColor: '#e5e7eb', timeVisible: true },
    rightPriceScale: { borderColor: '#e5e7eb' },
  })
  series = chart.addCandlestickSeries({
    upColor: '#16a34a', downColor: '#dc2626',
    borderUpColor: '#16a34a', borderDownColor: '#dc2626',
    wickUpColor: '#16a34a', wickDownColor: '#dc2626',
  })
  series.setData(genCandles(basePrices[symbol.value] || 100, 100))
  chart.timeScale().fitContent()
}

function connectWs() {
  if (ws) {
    ws.close()
    ws = null
  }

  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  ws = new WebSocket(`${proto}://${location.host}/ws/candles`)
  const channel = toChannel(symbol.value, interval.value)

  ws.onopen = () => {
    ws.send(JSON.stringify({ action: 'subscribe', channel }))
  }

  ws.onmessage = (evt) => {
    try {
      const msg = JSON.parse(evt.data)
      if (msg.channel !== channel) return
      const d = msg.data
      if (!d) return

      // CoinDCX candle fields: time (ms epoch), open, high, low, close
      const candle = {
        time:  Math.floor((d.time ?? d.t ?? d.timestamp) / 1000),
        open:  parseFloat(d.open  ?? d.o),
        high:  parseFloat(d.high  ?? d.h),
        low:   parseFloat(d.low   ?? d.l),
        close: parseFloat(d.close ?? d.c),
      }
      if (isNaN(candle.time) || isNaN(candle.open)) return
      series.update(candle)
    } catch (_) {}
  }

  ws.onerror = () => {}
  ws.onclose = () => {}
}

function render() {
  initChart()
  connectWs()
}

onMounted(() => render())
watch([symbol, interval], () => render())
onBeforeUnmount(() => {
  if (ws) ws.close()
  if (chart) chart.remove()
})
</script>
