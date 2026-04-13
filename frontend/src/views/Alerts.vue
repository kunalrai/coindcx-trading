<template>
  <div class="space-y-4">

    <!-- Summary bar -->
    <div class="glass-bright rounded-xl overflow-hidden">
      <div class="px-5 py-3 border-b flex items-center gap-3" style="border-color: var(--divider)">
        <h2 class="text-xs font-semibold uppercase tracking-widest mr-auto" style="color: var(--text-muted)">
          Signal Alerts
        </h2>
        <span v-if="loading" class="text-xs" style="color: var(--text-muted)">Loading…</span>
        <span class="text-xs" style="color: var(--text-muted)">{{ total }} total</span>
      </div>

      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead>
            <tr class="text-xs uppercase tracking-wider border-b"
              style="color: var(--text-muted); border-color: var(--divider)">
              <th class="px-5 py-2.5 text-left">Time</th>
              <th class="px-5 py-2.5 text-left">Pair</th>
              <th class="px-5 py-2.5 text-left">Signal</th>
              <th class="px-5 py-2.5 text-right">Price</th>
              <th class="px-5 py-2.5 text-right">EMA9</th>
              <th class="px-5 py-2.5 text-right">EMA15</th>
              <th class="px-5 py-2.5 text-right">Vol Ratio</th>
              <th class="px-5 py-2.5 text-center">Notified</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="alerts.length === 0 && !loading">
              <td colspan="8" class="text-center px-5 py-10 text-xs" style="color: var(--text-muted)">
                No signals fired yet. The checker runs every hour.
              </td>
            </tr>
            <tr v-for="row in alerts" :key="row.id"
              class="border-b transition-colors"
              style="border-color: var(--divider)"
              @mouseenter="e => e.currentTarget.style.background='var(--glass-bg)'"
              @mouseleave="e => e.currentTarget.style.background='transparent'">
              <td class="px-5 py-3 text-xs" style="color: var(--text-muted)">{{ fmtTime(row.fired_at) }}</td>
              <td class="px-5 py-3 text-xs font-medium" style="color: var(--text-primary)">{{ formatPair(row.pair) }}</td>
              <td class="px-5 py-3">
                <span class="text-xs px-2 py-0.5 rounded font-semibold"
                  style="background: rgba(16,185,129,0.15); color: #10b981; border: 1px solid rgba(16,185,129,0.3)">
                  {{ row.signal }}
                </span>
              </td>
              <td class="px-5 py-3 text-right font-mono text-xs" style="color: var(--text-primary)">${{ fmt(row.price) }}</td>
              <td class="px-5 py-3 text-right font-mono text-xs" style="color: #f59e0b">${{ fmt(row.ema9_1h) }}</td>
              <td class="px-5 py-3 text-right font-mono text-xs" style="color: #a78bfa">${{ fmt(row.ema15_1h) }}</td>
              <td class="px-5 py-3 text-right text-xs" style="color: var(--text-secondary)">{{ row.volume_ratio }}x</td>
              <td class="px-5 py-3 text-center text-xs">
                <span v-if="row.notified" style="color: #34d399">✓</span>
                <span v-else style="color: var(--text-muted)">—</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Pagination -->
      <div class="px-5 py-2.5 border-t flex items-center gap-3 text-xs"
        style="border-color: var(--divider); color: var(--text-muted)">
        <span class="mr-auto">{{ alerts.length }} of {{ total }}</span>
        <button @click="prevPage" :disabled="offset === 0"
          class="px-2 py-1 rounded-lg disabled:opacity-30"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-secondary)`">‹</button>
        <span>Page {{ page }}</span>
        <button @click="nextPage" :disabled="offset + pageSize >= total"
          class="px-2 py-1 rounded-lg disabled:opacity-30"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-secondary)`">›</button>
      </div>
    </div>

    <p v-if="error" class="text-xs px-3 py-2 rounded-lg"
      style="background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.2); color: #ef4444">
      {{ error }}
    </p>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'

const alerts  = ref([])
const total   = ref(0)
const loading = ref(false)
const error   = ref(null)
const offset  = ref(0)
const pageSize = 50

const page = computed(() => Math.floor(offset.value / pageSize) + 1)

const fmt = v => v == null ? '—' : Number(v).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })

const fmtTime = iso => {
  if (!iso) return '—'
  return new Date(iso).toLocaleString(undefined, {
    year: 'numeric', month: 'short', day: '2-digit',
    hour: '2-digit', minute: '2-digit', hour12: false,
  })
}

function formatPair(pair) {
  return pair.replace('B-', '').replace('_', '/')
}

async function load() {
  loading.value = true
  error.value   = null
  try {
    const res = await axios.get('/api/alerts', { params: { limit: pageSize, offset: offset.value } })
    alerts.value = res.data.items
    total.value  = res.data.total
    // Mark as read when user opens the page
    await axios.post('/api/alerts/mark-read')
  } catch (e) {
    error.value = e?.response?.data?.detail ?? 'Failed to load alerts'
  } finally {
    loading.value = false
  }
}

function prevPage() { offset.value = Math.max(0, offset.value - pageSize); load() }
function nextPage() { offset.value += pageSize; load() }

onMounted(load)
</script>
