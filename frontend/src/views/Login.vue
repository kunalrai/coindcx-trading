<template>
  <div class="min-h-screen flex items-center justify-center p-4"
    style="background: radial-gradient(ellipse at top left, var(--bg-base-2) 0%, var(--bg-base) 50%, var(--bg-base-3) 100%)">

    <!-- Orbs -->
    <div class="fixed inset-0 pointer-events-none overflow-hidden">
      <div class="absolute -top-32 -left-32 w-96 h-96 rounded-full"
        style="background: radial-gradient(circle, var(--orb-1) 0%, transparent 70%); filter: blur(60px)"></div>
      <div class="absolute bottom-0 right-0 w-80 h-80 rounded-full"
        style="background: radial-gradient(circle, var(--orb-2) 0%, transparent 70%); filter: blur(60px)"></div>
    </div>

    <div class="w-full max-w-sm relative">

      <!-- Logo -->
      <div class="flex flex-col items-center mb-8">
        <div class="w-12 h-12 rounded-2xl flex items-center justify-center text-white font-bold text-lg mb-3"
          style="background: linear-gradient(135deg, #3b82f6, #8b5cf6); box-shadow: 0 0 32px rgba(59,130,246,0.4)">
          CX
        </div>
        <h1 class="text-xl font-bold tracking-wide" style="color: var(--text-primary)">CoinDCX Futures</h1>
        <p class="text-sm mt-1" style="color: var(--text-muted)">Enter your API credentials to continue</p>
      </div>

      <!-- Card -->
      <div class="glass-bright p-6 space-y-4">

        <div>
          <label class="block text-xs font-medium mb-1.5 uppercase tracking-wider" style="color: var(--text-label)">
            API Key
          </label>
          <input
            v-model="apiKey"
            type="text"
            placeholder="Your CoinDCX API key"
            class="w-full px-3 py-2.5 rounded-lg text-sm outline-none transition-all duration-200"
            :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-primary)`"
            @focus="e => e.target.style.borderColor='rgba(59,130,246,0.5)'"
            @blur="e => e.target.style.borderColor='var(--glass-border)'"
          />
        </div>

        <div>
          <label class="block text-xs font-medium mb-1.5 uppercase tracking-wider" style="color: var(--text-label)">
            API Secret
          </label>
          <div class="relative">
            <input
              v-model="apiSecret"
              :type="showSecret ? 'text' : 'password'"
              placeholder="Your CoinDCX API secret"
              class="w-full px-3 py-2.5 rounded-lg text-sm outline-none transition-all duration-200 pr-10"
              :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-primary)`"
              @focus="e => e.target.style.borderColor='rgba(59,130,246,0.5)'"
              @blur="e => e.target.style.borderColor='var(--glass-border)'"
              @keyup.enter="login"
            />
            <button
              @click="showSecret = !showSecret"
              class="absolute right-3 top-1/2 -translate-y-1/2 text-xs transition-colors"
              :style="`color: var(--text-muted)`">
              {{ showSecret ? '🙈' : '👁' }}
            </button>
          </div>
        </div>

        <!-- Error -->
        <div v-if="error" class="text-xs px-3 py-2 rounded-lg"
          style="background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.2); color: #ef4444">
          {{ error }}
        </div>

        <!-- Submit -->
        <button
          @click="login"
          :disabled="loading || !apiKey || !apiSecret"
          class="w-full py-2.5 rounded-lg text-sm font-semibold transition-all duration-200 mt-2"
          :style="loading || !apiKey || !apiSecret
            ? 'background: rgba(59,130,246,0.3); color: rgba(255,255,255,0.4); cursor: not-allowed'
            : 'background: linear-gradient(135deg, #3b82f6, #6366f1); color: white; box-shadow: 0 4px 16px rgba(59,130,246,0.3); cursor: pointer'"
        >
          <span v-if="loading">Connecting…</span>
          <span v-else>Connect</span>
        </button>

      </div>

      <p class="text-center text-xs mt-4" style="color: var(--text-muted)">
        Credentials are stored locally and never shared.
      </p>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'

const router    = useRouter()
const apiKey    = ref('')
const apiSecret = ref('')
const showSecret= ref(false)
const loading   = ref(false)
const error     = ref('')

async function login() {
  if (!apiKey.value || !apiSecret.value) return
  loading.value = true
  error.value   = ''
  try {
    const res = await axios.post('/auth/login', {
      api_key:    apiKey.value,
      api_secret: apiSecret.value,
    })
    localStorage.setItem('auth', JSON.stringify({ user: res.data.user }))
    router.push('/')
  } catch (e) {
    error.value = e.response?.data?.detail || 'Invalid API credentials. Please check and try again.'
  } finally {
    loading.value = false
  }
}
</script>
