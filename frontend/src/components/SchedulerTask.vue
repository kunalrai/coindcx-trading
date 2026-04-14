<template>
  <div class="glass-bright rounded-lg overflow-hidden">
    <!-- Header (always visible) -->
    <div class="px-5 py-3.5 border-b flex items-center gap-3 cursor-pointer transition-colors"
      style="border-color: var(--divider)"
      @click="expanded = !expanded"
      @mouseenter="e => e.currentTarget.style.background = 'var(--glass-bg)'"
      @mouseleave="e => e.currentTarget.style.background = 'transparent'">

      <!-- Task name and interval -->
      <div class="flex-1">
        <p class="text-sm font-medium" style="color: var(--text-primary)">{{ task.task_name }}</p>
        <p class="text-xs" style="color: var(--text-muted)">{{ formatInterval(task.interval_seconds) }}</p>
      </div>

      <!-- Status badge -->
      <span class="text-xs px-2.5 py-1 rounded-full font-semibold" :style="statusStyle">
        {{ statusLabel }}
      </span>

      <!-- Chevron -->
      <div class="flex items-center transition-transform" :style="{ transform: expanded ? 'rotate(180deg)' : 'rotate(0)' }">
        <svg class="w-4 h-4" :style="{ color: 'var(--text-muted)' }" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 14l-7 7m0 0l-7-7m7 7V3" />
        </svg>
      </div>
    </div>

    <!-- Expanded content -->
    <div v-if="expanded" class="border-t space-y-4 px-5 py-4" style="border-color: var(--divider)">

      <!-- Enabled toggle -->
      <div class="flex items-center justify-between">
        <div>
          <p class="text-sm font-medium" style="color: var(--text-primary)">Enabled</p>
          <p class="text-xs" style="color: var(--text-muted)">Enable or disable this task</p>
        </div>
        <label class="flex items-center cursor-pointer">
          <input type="checkbox" :checked="task.enabled" @change="toggleEnabled" class="hidden" />
          <div class="relative w-10 h-6 rounded-full transition-colors"
            :style="{ background: task.enabled ? '#34d399' : 'var(--input-bg)' }">
            <div class="absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full transition-transform"
              :style="{ transform: task.enabled ? 'translateX(16px)' : 'translateX(0)' }" />
          </div>
        </label>
      </div>

      <!-- Interval input and button -->
      <div class="space-y-2">
        <label class="block text-xs font-medium uppercase tracking-wider" style="color: var(--text-label)">
          Interval (seconds, min 10)
        </label>
        <div class="flex gap-2">
          <input v-model.number="editInterval" type="number" min="10" placeholder="e.g. 30"
            class="flex-1 px-3 py-2.5 rounded-lg text-sm outline-none"
            :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-primary)`" />
          <button @click="updateInterval" :disabled="isSaving"
            class="px-4 py-2.5 rounded-lg text-xs font-semibold transition-all"
            style="background: rgba(59,130,246,0.1); border: 1px solid rgba(59,130,246,0.3); color: #3b82f6">
            {{ isSaving ? 'Updating...' : 'Update' }}
          </button>
        </div>
      </div>

      <!-- Run Now button -->
      <button @click="triggerTask" :disabled="isTriggering"
        class="w-full px-4 py-2.5 rounded-lg text-sm font-semibold transition-all"
        style="background: rgba(34,197,94,0.1); border: 1px solid rgba(34,197,94,0.3); color: #22c55e">
        {{ isTriggering ? 'Queuing...' : 'Run Now' }}
      </button>

      <!-- Execution History section -->
      <div class="space-y-2 border-t pt-4" style="border-color: var(--divider)">
        <button @click="historyExpanded = !historyExpanded"
          class="flex items-center gap-2 w-full text-left"
          style="color: var(--text-primary)">
          <div class="flex items-center transition-transform" :style="{ transform: historyExpanded ? 'rotate(180deg)' : 'rotate(0)' }">
            <svg class="w-4 h-4" :style="{ color: 'var(--text-muted)' }" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 14l-7 7m0 0l-7-7m7 7V3" />
            </svg>
          </div>
          <span class="text-sm font-medium">Execution History</span>
        </button>

        <!-- History table -->
        <div v-if="historyExpanded" class="overflow-x-auto">
          <table class="w-full text-xs">
            <thead>
              <tr class="text-xs uppercase tracking-wider border-b"
                style="color: var(--text-muted); border-color: var(--divider)">
                <th class="px-3 py-2 text-left">Time</th>
                <th class="px-3 py-2 text-left">Status</th>
                <th class="px-3 py-2 text-right">Duration</th>
                <th class="px-3 py-2 text-left">Summary</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="history.length === 0 && !loadingHistory">
                <td colspan="4" class="text-center px-3 py-4" style="color: var(--text-muted)">
                  No execution history yet
                </td>
              </tr>
              <tr v-for="exec in history" :key="exec.id"
                class="border-b transition-colors"
                style="border-color: var(--divider)"
                @mouseenter="e => e.currentTarget.style.background = 'var(--glass-bg)'"
                @mouseleave="e => e.currentTarget.style.background = 'transparent'">
                <td class="px-3 py-2.5 text-xs" style="color: var(--text-muted)">{{ formatTime(exec.started_at) }}</td>
                <td class="px-3 py-2.5 text-xs">
                  <span class="px-2 py-0.5 rounded font-semibold" :style="getStatusStyle(exec.status)">
                    {{ exec.status }}
                  </span>
                </td>
                <td class="px-3 py-2.5 text-right text-xs" style="color: var(--text-secondary)">
                  {{ exec.duration_ms != null ? (exec.duration_ms + 'ms') : '—' }}
                </td>
                <td class="px-3 py-2.5 text-xs" style="color: var(--text-muted)">
                  {{ exec.data_summary || (exec.error_message || '—') }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- Load More button -->
        <button v-if="historyExpanded && hasMoreHistory" @click="loadMoreHistory" :disabled="loadingHistory"
          class="w-full px-3 py-2 text-xs rounded-lg transition-all"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-secondary); opacity: ${loadingHistory ? 0.5 : 1}`">
          {{ loadingHistory ? 'Loading...' : 'Load More' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'

const props = defineProps({
  task: {
    type: Object,
    required: true,
    // task_id, task_name, enabled, interval_seconds, default_interval_seconds,
    // last_run_at, last_status, next_run_at, is_running
  }
})

// Reactive state
const expanded = ref(false)
const editInterval = ref(props.task.interval_seconds)
const isSaving = ref(false)
const isTriggering = ref(false)
const history = ref([])
const historyExpanded = ref(false)
const historyLimit = ref(10)
const hasMoreHistory = ref(false)
const loadingHistory = ref(false)

// Computed status label and style
const statusLabel = computed(() => {
  if (props.task.is_running) return 'Running'
  if (props.task.last_status === 'success') return 'Success'
  if (props.task.last_status === 'failed') return 'Failed'
  return 'None'
})

const statusStyle = computed(() => {
  const status = props.task.last_status
  const isRunning = props.task.is_running

  if (isRunning) {
    return 'background: rgba(59,130,246,0.15); border: 1px solid rgba(59,130,246,0.3); color: #3b82f6'
  }
  if (status === 'success') {
    return 'background: rgba(52,211,153,0.15); border: 1px solid rgba(52,211,153,0.3); color: #34d399'
  }
  if (status === 'failed') {
    return 'background: rgba(239,68,68,0.15); border: 1px solid rgba(239,68,68,0.3); color: #ef4444'
  }
  return 'background: rgba(107,114,128,0.15); border: 1px solid rgba(107,114,128,0.3); color: #6b7280'
})

// Helper functions
function formatInterval(seconds) {
  if (seconds < 60) return `${seconds}s`
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m`
  return `${Math.floor(seconds / 3600)}h`
}

function formatTime(isoString) {
  if (!isoString) return '—'
  const date = new Date(isoString)
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  })
}

function getStatusStyle(status) {
  if (status === 'success') {
    return 'background: rgba(52,211,153,0.15); border: 1px solid rgba(52,211,153,0.3); color: #34d399; border: none'
  }
  if (status === 'failed') {
    return 'background: rgba(239,68,68,0.15); border: 1px solid rgba(239,68,68,0.3); color: #ef4444; border: none'
  }
  return 'background: rgba(107,114,128,0.15); border: 1px solid rgba(107,114,128,0.3); color: #6b7280; border: none'
}

// API calls
async function toggleEnabled() {
  isSaving.value = true
  try {
    await axios.post(`/api/scheduler/tasks/${props.task.task_id}/config`, {
      enabled: !props.task.enabled,
    })
    props.task.enabled = !props.task.enabled
  } catch (error) {
    console.error('Failed to toggle enabled:', error)
  } finally {
    isSaving.value = false
  }
}

async function updateInterval() {
  if (editInterval.value < 10) {
    console.error('Interval must be at least 10 seconds')
    return
  }

  isSaving.value = true
  try {
    await axios.post(`/api/scheduler/tasks/${props.task.task_id}/config`, {
      interval_seconds: editInterval.value,
    })
    props.task.interval_seconds = editInterval.value
  } catch (error) {
    console.error('Failed to update interval:', error)
    editInterval.value = props.task.interval_seconds
  } finally {
    isSaving.value = false
  }
}

async function triggerTask() {
  isTriggering.value = true
  try {
    await axios.post(`/api/scheduler/tasks/${props.task.task_id}/trigger`)
  } catch (error) {
    console.error('Failed to trigger task:', error)
  } finally {
    isTriggering.value = false
  }
}

async function loadHistory() {
  loadingHistory.value = true
  try {
    const res = await axios.get(`/api/scheduler/tasks/${props.task.task_id}/history`, {
      params: { limit: historyLimit.value, offset: 0 }
    })
    history.value = res.data.items
    hasMoreHistory.value = res.data.items.length === historyLimit.value
  } catch (error) {
    console.error('Failed to load history:', error)
  } finally {
    loadingHistory.value = false
  }
}

async function loadMoreHistory() {
  loadingHistory.value = true
  try {
    const res = await axios.get(`/api/scheduler/tasks/${props.task.task_id}/history`, {
      params: { limit: historyLimit.value, offset: history.value.length }
    })
    history.value.push(...res.data.items)
    hasMoreHistory.value = res.data.items.length === historyLimit.value
  } catch (error) {
    console.error('Failed to load more history:', error)
  } finally {
    loadingHistory.value = false
  }
}

// Load history when history section is expanded
function handleHistoryToggle() {
  if (historyExpanded.value && history.value.length === 0) {
    loadHistory()
  }
}

// Watch historyExpanded to load history on first expand
const originalHistoryExpanded = historyExpanded.value
import { watch } from 'vue'
watch(historyExpanded, (newVal) => {
  if (newVal && history.value.length === 0) {
    loadHistory()
  }
})
</script>
