<template>
  <div class="space-y-4">
    <div class="grid grid-cols-3 gap-4">
      <div v-for="s in summary" :key="s.label" class="bg-white rounded-xl border border-gray-200 shadow-sm p-4">
        <p class="text-xs text-gray-500 uppercase tracking-wider mb-1">{{ s.label }}</p>
        <p class="text-xl font-bold" :class="s.val >= 0 ? 'text-green-600' : 'text-red-600'">
          {{ s.val >= 0 ? '+' : '' }}${{ s.val }}
        </p>
      </div>
    </div>
    <div class="bg-white rounded-xl border border-gray-200 shadow-sm p-4">
      <h2 class="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-4">Daily Realised PnL</h2>
      <table class="w-full text-sm">
        <thead>
          <tr class="text-xs text-gray-400 uppercase border-b border-gray-100">
            <th class="text-left py-2 pr-4">Date</th>
            <th class="text-right py-2 pr-4">Trades</th>
            <th class="text-right py-2 pr-4">Gross PnL</th>
            <th class="text-right py-2 pr-4">Fees</th>
            <th class="text-right py-2">Net PnL</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rows" :key="r.date" class="border-b border-gray-50 hover:bg-gray-50">
            <td class="py-2.5 pr-4 text-gray-700">{{ r.date }}</td>
            <td class="py-2.5 pr-4 text-right text-gray-500">{{ r.trades }}</td>
            <td class="py-2.5 pr-4 text-right" :class="r.gross >= 0 ? 'text-green-600' : 'text-red-600'">
              {{ r.gross >= 0 ? '+' : '' }}${{ r.gross }}
            </td>
            <td class="py-2.5 pr-4 text-right text-gray-500">-${{ r.fees }}</td>
            <td class="py-2.5 text-right font-semibold" :class="r.net >= 0 ? 'text-green-600' : 'text-red-600'">
              {{ r.net >= 0 ? '+' : '' }}${{ r.net }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'

const rows = ref([])

onMounted(async () => {
  const res = await fetch('/api/pnl/daily?days=30')
  const data = await res.json()
  rows.value = data.map(r => ({
    date: r.day,
    trades: r.trades,
    gross: r.gross,
    fees: r.fees,
    net: r.net,
  }))
})

const today = new Date().toISOString().slice(0, 10)
const weekAgo = new Date(Date.now() - 7 * 86400_000).toISOString().slice(0, 10)

const summary = computed(() => {
  const todayNet = rows.value.filter(r => r.date === today).reduce((s, r) => s + r.net, 0)
  const weekNet  = rows.value.filter(r => r.date >= weekAgo).reduce((s, r) => s + r.net, 0)
  const monthNet = rows.value.reduce((s, r) => s + r.net, 0)
  return [
    { label: 'Today',      val: Math.round(todayNet * 100) / 100 },
    { label: 'This Week',  val: Math.round(weekNet  * 100) / 100 },
    { label: 'This Month', val: Math.round(monthNet * 100) / 100 },
  ]
})
</script>
