<template>
  <div class="space-y-4">

    <!-- Summary bar -->
    <div class="grid grid-cols-3 gap-4">
      <div class="glass-bright p-4">
        <p class="text-xs uppercase tracking-widest font-medium mb-1" style="color: var(--text-label)">Open Positions</p>
        <p class="text-2xl font-bold" style="color: var(--text-primary)">{{ positions.length }}</p>
      </div>
      <div class="glass-bright p-4">
        <p class="text-xs uppercase tracking-widest font-medium mb-1" style="color: var(--text-label)">Total Unrealised PnL</p>
        <p class="text-2xl font-bold" :style="totalPnl >= 0 ? 'color: #10b981' : 'color: #ef4444'">
          {{ totalPnl >= 0 ? '+' : '' }}${{ fmt(totalPnl) }}
        </p>
      </div>
      <div class="glass-bright p-4">
        <p class="text-xs uppercase tracking-widest font-medium mb-1" style="color: var(--text-label)">Total Locked Margin</p>
        <p class="text-2xl font-bold" style="color: var(--text-primary)">${{ fmt(totalMargin) }}</p>
      </div>
    </div>

    <!-- Table -->
    <div class="glass-bright overflow-x-auto">
      <table class="w-full text-sm">
        <thead>
          <tr class="text-xs uppercase font-medium border-b" style="color: var(--text-muted); border-color: var(--divider)">
            <th class="text-left px-4 py-3">Pair</th>
            <th class="text-left px-4 py-3">Side</th>
            <th class="text-right px-4 py-3">Size</th>
            <th class="text-right px-4 py-3">Entry Price</th>
            <th class="text-right px-4 py-3">Mark Price</th>
            <th class="text-right px-4 py-3">Liq. Price</th>
            <th class="text-right px-4 py-3">Leverage</th>
            <th class="text-right px-4 py-3">Margin</th>
            <th class="text-right px-4 py-3">Unrealised PnL</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="loading">
            <td colspan="9" class="px-4 py-10 text-center text-sm" style="color: var(--text-muted)">Loading…</td>
          </tr>
          <tr v-else-if="positions.length === 0">
            <td colspan="9" class="px-4 py-10 text-center text-sm" style="color: var(--text-muted)">No open positions</td>
          </tr>
          <tr v-for="p in positions" :key="p.pair"
            class="border-b transition-colors duration-150"
            style="border-color: var(--divider)"
            @mouseenter="e => e.currentTarget.style.background='var(--row-hover)'"
            @mouseleave="e => e.currentTarget.style.background='transparent'">
            <td class="px-4 py-3 font-semibold" style="color: var(--text-primary)">{{ p.pair }}</td>
            <td class="px-4 py-3">
              <span class="px-2 py-0.5 rounded text-xs font-bold"
                :style="p.side === 'LONG'
                  ? 'background: rgba(16,185,129,0.12); color: #10b981; border: 1px solid rgba(16,185,129,0.25)'
                  : 'background: rgba(239,68,68,0.12); color: #ef4444; border: 1px solid rgba(239,68,68,0.25)'">
                {{ p.side }}
              </span>
            </td>
            <td class="px-4 py-3 text-right" style="color: var(--text-secondary)">{{ p.size }}</td>
            <td class="px-4 py-3 text-right" style="color: var(--text-secondary)">${{ fmt(p.avg_price) }}</td>
            <td class="px-4 py-3 text-right font-medium" style="color: var(--text-primary)">${{ fmt(p.mark_price) }}</td>
            <td class="px-4 py-3 text-right" style="color: #f59e0b">${{ fmt(p.liquidation_price) }}</td>
            <td class="px-4 py-3 text-right" style="color: var(--text-muted)">
              {{ p.leverage }}x
              <span class="ml-1 text-xs" style="color: var(--text-muted)">{{ p.margin_type }}</span>
            </td>
            <td class="px-4 py-3 text-right" style="color: var(--text-secondary)">${{ fmt(p.locked_margin) }}</td>
            <td class="px-4 py-3 text-right font-semibold"
              :style="p.pnl >= 0 ? 'color: #10b981' : 'color: #ef4444'">
              {{ p.pnl >= 0 ? '+' : '' }}${{ fmt(p.pnl) }}
              <span class="text-xs ml-1">({{ p.pnl_pct >= 0 ? '+' : '' }}{{ p.pnl_pct }}%)</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <p class="text-xs text-right" style="color: var(--text-muted)">
      Last synced: {{ lastSynced }}
    </p>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import axios from 'axios'

const loading   = ref(true)
const positions = ref([])

const totalPnl    = computed(() => positions.value.reduce((a, p) => a + p.pnl, 0))
const totalMargin = computed(() => positions.value.reduce((a, p) => a + p.locked_margin, 0))
const lastSynced  = computed(() => {
  const ts = positions.value[0]?.synced_at
  return ts ? new Date(ts).toLocaleTimeString() : '—'
})

function fmt(n) {
  return Number(n ?? 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 4 })
}

async function load() {
  try {
    const res = await axios.get('/api/positions')
    positions.value = res.data.active || []
  } catch (e) {
    console.error('Positions fetch error:', e)
  } finally {
    loading.value = false
  }
}

let interval
onMounted(() => { load(); interval = setInterval(load, 30_000) })
onUnmounted(() => clearInterval(interval))
</script>
