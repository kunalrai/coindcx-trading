<template>
  <div class="space-y-4">
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
      <div v-for="s in stats" :key="s.label" class="bg-white rounded-xl border border-gray-200 shadow-sm p-4">
        <p class="text-xs text-gray-500 uppercase tracking-wider mb-1">{{ s.label }}</p>
        <p class="text-2xl font-bold text-gray-900">{{ s.value }}</p>
        <p class="text-xs text-gray-500 mt-1">{{ s.sub }}</p>
      </div>
    </div>

    <div class="bg-white rounded-xl border border-gray-200 shadow-sm p-4">
      <h2 class="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-4">Margin Usage by Position</h2>
      <div class="space-y-4">
        <div v-for="p in positions" :key="p.symbol">
          <div class="flex justify-between text-sm mb-1">
            <span class="font-medium text-gray-900">{{ p.symbol }}</span>
            <span class="text-gray-500">${{ p.margin }} / {{ p.leverage }}x</span>
          </div>
          <div class="h-2 bg-gray-100 rounded-full overflow-hidden">
            <div class="h-full rounded-full bg-blue-500" :style="'width:' + p.pct + '%'"></div>
          </div>
          <div class="flex justify-between text-xs text-gray-400 mt-1">
            <span>Liq. at {{ p.liq }}</span>
            <span>{{ p.pct }}% of total margin</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
const stats = [
  { label: 'Total Balance',    value: '$12,480', sub: 'Wallet balance' },
  { label: 'Used Margin',      value: '$4,270',  sub: '34.2% utilised' },
  { label: 'Available Margin', value: '$8,210',  sub: 'Free to trade'  },
  { label: 'Margin Ratio',     value: '34.2%',   sub: 'Safe < 80%'     },
]
const positions = [
  { symbol: 'BTCUSDT', margin: '2,448', leverage: 10, pct: 57, liq: '$74,300' },
  { symbol: 'SOLUSDT', margin: '1,822', leverage:  5, pct: 43, liq: '$163.40' },
]
</script>
