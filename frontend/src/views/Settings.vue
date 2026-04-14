<template>
  <div class="max-w-xl space-y-4">

    <!-- API credentials -->
    <div class="glass-bright p-6 space-y-4">
      <h2 class="text-xs font-semibold uppercase tracking-widest" style="color: var(--text-muted)">CoinDCX API</h2>
      <div>
        <label class="block text-xs font-medium mb-1.5 uppercase tracking-wider" style="color: var(--text-label)">API Key</label>
        <input v-model="form.api_key" type="password" placeholder="Enter API key"
          class="w-full px-3 py-2.5 rounded-lg text-sm outline-none"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-primary)`" />
      </div>
      <div>
        <label class="block text-xs font-medium mb-1.5 uppercase tracking-wider" style="color: var(--text-label)">Secret Key</label>
        <input v-model="form.secret_key" type="password" placeholder="Enter secret key"
          class="w-full px-3 py-2.5 rounded-lg text-sm outline-none"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-primary)`" />
      </div>
    </div>

    <!-- Preferences -->
    <div class="glass-bright p-6 space-y-4">
      <h2 class="text-xs font-semibold uppercase tracking-widest" style="color: var(--text-muted)">Preferences</h2>

      <div class="flex items-center justify-between">
        <div>
          <p class="text-sm font-medium" style="color: var(--text-primary)">Auto-refresh interval</p>
          <p class="text-xs" style="color: var(--text-muted)">How often to sync from CoinDCX</p>
        </div>
        <select v-model="form.refresh_interval"
          class="text-sm px-3 py-1.5 rounded-lg outline-none"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-primary)`">
          <option value="10">10s</option>
          <option value="30">30s</option>
          <option value="60">1 min</option>
          <option value="300">5 min</option>
        </select>
      </div>

      <div class="flex items-center justify-between">
        <div>
          <p class="text-sm font-medium" style="color: var(--text-primary)">Currency display</p>
          <p class="text-xs" style="color: var(--text-muted)">Base currency for values</p>
        </div>
        <select v-model="form.currency"
          class="text-sm px-3 py-1.5 rounded-lg outline-none"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-primary)`">
          <option>USDT</option>
          <option>INR</option>
        </select>
      </div>

      <div class="flex items-center justify-between">
        <div>
          <p class="text-sm font-medium" style="color: var(--text-primary)">Timezone</p>
          <p class="text-xs" style="color: var(--text-muted)">Used to display timestamps</p>
        </div>
        <select v-model="form.timezone"
          class="text-sm px-3 py-1.5 rounded-lg outline-none"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-primary)`">
          <option value="UTC">UTC</option>
          <option value="Asia/Kolkata">India (IST, +5:30)</option>
          <option value="Asia/Dubai">Dubai (GST, +4:00)</option>
          <option value="Asia/Singapore">Singapore (SGT, +8:00)</option>
          <option value="Asia/Tokyo">Tokyo (JST, +9:00)</option>
          <option value="Europe/London">London (GMT/BST)</option>
          <option value="Europe/Paris">Paris (CET/CEST)</option>
          <option value="America/New_York">New York (ET)</option>
          <option value="America/Chicago">Chicago (CT)</option>
          <option value="America/Los_Angeles">Los Angeles (PT)</option>
        </select>
      </div>
    </div>

    <!-- Scheduler Tasks -->
    <div class="space-y-3">
      <h2 class="text-xs font-semibold uppercase tracking-widest" style="color: var(--text-muted)">Scheduler Tasks</h2>
      <div v-if="tasksLoading" class="text-xs" style="color: var(--text-muted)">Loading tasks...</div>
      <div v-else-if="schedulerTasks.length === 0" class="text-xs px-3 py-2 rounded-lg"
        style="background: rgba(107,114,128,0.1); border: 1px solid rgba(107,114,128,0.2); color: var(--text-muted)">
        No scheduler tasks available
      </div>
      <SchedulerTask v-for="task in schedulerTasks" :key="task.task_id" :task="task" />
    </div>

    <!-- Telegram -->
    <div class="glass-bright p-6 space-y-4">
      <h2 class="text-xs font-semibold uppercase tracking-widest" style="color: var(--text-muted)">Telegram Alerts</h2>
      <p class="text-xs" style="color: var(--text-muted)">
        Create a bot via @BotFather, then message your bot to get your chat ID via @userinfobot.
      </p>
      <div>
        <label class="block text-xs font-medium mb-1.5 uppercase tracking-wider" style="color: var(--text-label)">Bot Token</label>
        <input v-model="form.telegram_bot_token" type="password" placeholder="123456:ABC-DEF..."
          class="w-full px-3 py-2.5 rounded-lg text-sm outline-none"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-primary)`" />
      </div>
      <div>
        <label class="block text-xs font-medium mb-1.5 uppercase tracking-wider" style="color: var(--text-label)">Chat ID</label>
        <input v-model="form.telegram_chat_id" type="text" placeholder="e.g. 123456789"
          class="w-full px-3 py-2.5 rounded-lg text-sm outline-none"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-primary)`" />
      </div>
      <button @click="testTelegram" :disabled="testingTelegram"
        class="px-4 py-2 rounded-lg text-xs font-semibold transition-all"
        style="background: rgba(52,211,153,0.1); border: 1px solid rgba(52,211,153,0.3); color: #34d399">
        {{ testingTelegram ? 'Sending…' : 'Send Test Message' }}
      </button>
      <div v-if="telegramMessage" class="text-xs px-3 py-2 rounded-lg"
        :style="telegramMessage.ok
          ? 'background: rgba(52,211,153,0.1); border: 1px solid rgba(52,211,153,0.2); color: #34d399'
          : 'background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.2); color: #ef4444'">
        {{ telegramMessage.text }}
      </div>
    </div>

    <!-- Feedback -->
    <div v-if="message" class="text-xs px-3 py-2 rounded-lg"
      :style="message.ok
        ? 'background: rgba(52,211,153,0.1); border: 1px solid rgba(52,211,153,0.2); color: #34d399'
        : 'background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.2); color: #ef4444'">
      {{ message.text }}
    </div>

    <button @click="save" :disabled="saving"
      class="px-5 py-2.5 rounded-lg text-sm font-semibold transition-all duration-200"
      style="background: linear-gradient(135deg, #3b82f6, #6366f1); color: white; box-shadow: 0 4px 16px rgba(59,130,246,0.3)">
      {{ saving ? 'Saving…' : 'Save Settings' }}
    </button>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'
import SchedulerTask from '../components/SchedulerTask.vue'

const form = ref({
  api_key:              '',
  secret_key:           '',
  refresh_interval:     '30',
  currency:             'USDT',
  timezone:             'UTC',
  telegram_bot_token:   '',
  telegram_chat_id:     '',
})
const saving = ref(false)
const message = ref(null)

const testingTelegram = ref(false)
const telegramMessage = ref(null)

const schedulerTasks = ref([])
const tasksLoading = ref(false)

async function testTelegram() {
  testingTelegram.value = true
  telegramMessage.value = null
  try {
    // Save current token+chat_id first so the backend can use them
    await axios.post('/settings', {
      telegram_bot_token: form.value.telegram_bot_token,
      telegram_chat_id:   form.value.telegram_chat_id,
    })
    await axios.post('/api/alerts/test-telegram')
    telegramMessage.value = { ok: true, text: 'Test message sent! Check your Telegram.' }
  } catch {
    telegramMessage.value = { ok: false, text: 'Failed — check your bot token and chat ID.' }
  } finally {
    testingTelegram.value = false
  }
}

onMounted(async () => {
  try {
    const res = await axios.get('/settings')
    Object.assign(form.value, res.data)
  } catch {
    // no settings yet — use defaults
  }

  // Load scheduler tasks
  tasksLoading.value = true
  try {
    const res = await axios.get('/api/scheduler/tasks')
    schedulerTasks.value = res.data.items
  } catch {
    // Failed to load tasks — just proceed without them
  } finally {
    tasksLoading.value = false
  }
})

async function save() {
  saving.value = true
  message.value = null
  try {
    await axios.post('/settings', form.value)
    message.value = { ok: true, text: 'Settings saved.' }
  } catch {
    message.value = { ok: false, text: 'Failed to save settings.' }
  } finally {
    saving.value = false
  }
}
</script>
