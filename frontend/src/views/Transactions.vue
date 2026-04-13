<template>
  <div class="space-y-4">

    <!-- Filters -->
    <div class="glass-bright p-4 flex flex-wrap items-center gap-3">
      <!-- Side filter -->
      <div class="flex gap-1 p-1 rounded-lg" style="background: var(--tab-wrap-bg)">
        <button v-for="s in sides" :key="s"
          @click="filterSide = s"
          class="px-3 py-1.5 rounded-md text-xs font-medium transition-all duration-200"
          :style="filterSide === s
            ? `background: var(--tab-active-bg); color: var(--tab-active-text); border: 1px solid var(--tab-active-border)`
            : `color: var(--tab-inactive); border: 1px solid transparent`">
          {{ s }}
        </button>
      </div>

      <!-- Pair filter -->
      <input v-model="filterPair" placeholder="Filter by pair…" @keyup.enter="load"
        class="text-xs px-3 py-1.5 rounded-lg outline-none"
        :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-primary); width: 160px`" />

      <button @click="load"
        class="text-xs px-3 py-1.5 rounded-lg font-medium transition-all"
        style="background: rgba(59,130,246,0.15); color: #3b82f6; border: 1px solid rgba(59,130,246,0.3)">
        Apply
      </button>

      <span class="ml-auto text-xs" style="color: var(--text-muted)">
        {{ total.toLocaleString() }} trades
      </span>
    </div>

    <!-- Table -->
    <div class="glass-bright overflow-x-auto">
      <table class="w-full text-sm">
        <thead>
          <tr class="text-xs uppercase font-medium border-b" style="color: var(--text-muted); border-color: var(--divider)">
            <th class="text-left px-4 py-3">Time</th>
            <th class="text-left px-4 py-3">Pair</th>
            <th class="text-left px-4 py-3">Side</th>
            <th class="text-left px-4 py-3">Type</th>
            <th class="text-right px-4 py-3">Qty</th>
            <th class="text-right px-4 py-3">Price</th>
            <th class="text-right px-4 py-3">Fee</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="loading">
            <td colspan="7" class="px-4 py-10 text-center text-sm" style="color: var(--text-muted)">Loading…</td>
          </tr>
          <tr v-else-if="items.length === 0">
            <td colspan="7" class="px-4 py-10 text-center text-sm" style="color: var(--text-muted)">No transactions found</td>
          </tr>
          <tr v-for="tx in items" :key="tx.fill_id"
            class="border-b transition-colors duration-150"
            style="border-color: var(--divider)"
            @mouseenter="e => e.currentTarget.style.background='var(--row-hover)'"
            @mouseleave="e => e.currentTarget.style.background='transparent'">
            <td class="px-4 py-3 text-xs" style="color: var(--text-muted)">{{ fmtTime(tx.executed_at) }}</td>
            <td class="px-4 py-3 font-semibold" style="color: var(--text-primary)">{{ tx.pair }}</td>
            <td class="px-4 py-3">
              <span class="px-2 py-0.5 rounded text-xs font-bold"
                :style="tx.side === 'BUY'
                  ? 'background: rgba(16,185,129,0.12); color: #10b981; border: 1px solid rgba(16,185,129,0.25)'
                  : 'background: rgba(239,68,68,0.12); color: #ef4444; border: 1px solid rgba(239,68,68,0.25)'">
                {{ tx.side }}
              </span>
            </td>
            <td class="px-4 py-3 text-xs" style="color: var(--text-muted)">
              {{ tx.is_maker ? 'MAKER' : 'TAKER' }}
            </td>
            <td class="px-4 py-3 text-right" style="color: var(--text-secondary)">{{ fmt(tx.quantity) }}</td>
            <td class="px-4 py-3 text-right font-medium" style="color: var(--text-primary)">${{ fmt(tx.price) }}</td>
            <td class="px-4 py-3 text-right" style="color: var(--text-muted)">${{ fmt(tx.fee_amount) }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Pagination -->
    <div v-if="total > limit" class="flex items-center justify-between px-1">
      <button @click="prev" :disabled="offset === 0"
        class="text-xs px-3 py-1.5 rounded-lg transition-all"
        :style="offset === 0
          ? 'opacity: 0.3; cursor: not-allowed; color: var(--text-muted)'
          : 'color: #3b82f6; background: rgba(59,130,246,0.1); border: 1px solid rgba(59,130,246,0.2)'">
        ← Prev
      </button>
      <span class="text-xs" style="color: var(--text-muted)">
        {{ offset + 1 }}–{{ Math.min(offset + limit, total) }} of {{ total.toLocaleString() }}
      </span>
      <button @click="next" :disabled="offset + limit >= total"
        class="text-xs px-3 py-1.5 rounded-lg transition-all"
        :style="offset + limit >= total
          ? 'opacity: 0.3; cursor: not-allowed; color: var(--text-muted)'
          : 'color: #3b82f6; background: rgba(59,130,246,0.1); border: 1px solid rgba(59,130,246,0.2)'">
        Next →
      </button>
    </div>

  </div>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import axios from 'axios'

const sides      = ['ALL', 'BUY', 'SELL']
const filterSide = ref('ALL')
const filterPair = ref('')
const loading    = ref(true)
const items      = ref([])
const total      = ref(0)
const limit      = 50
const offset     = ref(0)

function fmt(n) {
  return Number(n ?? 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 4 })
}

function fmtTime(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('en-GB', {
    day: '2-digit', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit', second: '2-digit',
  })
}

async function load() {
  loading.value = true
  try {
    const params = { limit, offset: offset.value }
    if (filterSide.value !== 'ALL') params.side = filterSide.value
    if (filterPair.value.trim())    params.pair = filterPair.value.trim().toUpperCase()

    const res = await axios.get('/api/transactions', { params })
    items.value = res.data.items
    total.value = res.data.total
  } catch (e) {
    console.error('Transactions fetch error:', e)
  } finally {
    loading.value = false
  }
}

function prev() { offset.value = Math.max(0, offset.value - limit); load() }
function next() { offset.value = offset.value + limit; load() }

watch(filterSide, () => { offset.value = 0; load() })

onMounted(load)
</script>
