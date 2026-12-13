<!-- The AI accounts a person can build with, one card each: ChatGPT and
     Gemini today. Used by the first-time setup screen and by Settings.

     Each card names the account, says what it uses, shows Connected or Not
     connected, and offers Connect (or a quiet Disconnect once connected).
     Connecting isn't set up on the server yet, so a press shows the server's
     own sentence on that card. Claude is named underneath, with why it can't
     be connected. -->
<template>
  <div>
    <!-- Loading: two quiet placeholder cards, never a spinner -->
    <div v-if="loading" class="grid gap-4" role="status" aria-live="polite">
      <span class="sr-only">Loading your AI accounts…</span>
      <div v-for="n in 2" :key="n" :class="[card, 'p-6']" aria-hidden="true">
        <div class="h-5 w-32 rounded-full bg-sl-chip-bg-hover animate-pulse motion-reduce:animate-none"></div>
        <div class="mt-3 h-4 w-64 max-w-full rounded-full bg-sl-chip-bg animate-pulse motion-reduce:animate-none"></div>
      </div>
    </div>

    <div v-else-if="loadError" :class="[card, 'p-6 flex flex-wrap items-center justify-between gap-4']">
      <p class="m-0 text-[0.9375rem] text-sl-text" role="alert">{{ loadError }}</p>
      <button type="button" :class="outlineBtn" @click="load">Try again</button>
    </div>

    <ul v-else class="m-0 p-0 list-none grid gap-4">
      <li
        v-for="account in accounts"
        :key="account.provider"
        :class="[card, 'ai-account p-6']"
        :data-provider="account.provider"
      >
        <div class="flex flex-wrap items-start justify-between gap-4">
          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center gap-3">
              <component :is="headingTag" class="m-0 font-sl-display text-[1.25rem] font-bold tracking-[-0.015em] text-sl-text">
                {{ account.name }}
              </component>
              <span
                class="ai-account__status inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full border border-sl-line text-[0.75rem] font-semibold whitespace-nowrap"
                :class="account.connected ? 'text-sl-text' : 'text-sl-muted'"
              >
                <span
                  class="w-1.5 h-1.5 rounded-full"
                  :class="account.connected ? 'bg-sl-ok' : 'bg-sl-faint'"
                  aria-hidden="true"
                ></span>
                {{ account.connected ? 'Connected' : 'Not connected' }}
              </span>
            </div>
            <p class="mt-2 mb-0 text-[0.9375rem] leading-[1.5] text-sl-muted">{{ account.note }}</p>
            <p v-if="account.connected && account.account_email" class="mt-1 mb-0 text-[0.875rem] text-sl-muted">
              Connected as <span class="text-sl-text">{{ account.account_email }}</span>
            </p>
          </div>

          <div class="flex items-center gap-2">
            <button
              v-if="account.connected"
              type="button"
              :class="quietBtn"
              :disabled="busy[account.provider]"
              @click="disconnect(account)"
            >
              {{ busy[account.provider] ? 'Disconnecting…' : 'Disconnect' }}
            </button>
            <button
              v-else
              type="button"
              :class="outlineBtn"
              :disabled="busy[account.provider]"
              :aria-describedby="messages[account.provider] ? `ai-account-${account.provider}-message` : undefined"
              @click="connect(account)"
            >
              {{ busy[account.provider] ? 'Connecting…' : `Connect ${account.name}` }}
            </button>
          </div>
        </div>

        <p
          v-if="messages[account.provider]"
          :id="`ai-account-${account.provider}-message`"
          role="status"
          class="ai-account__message mt-4 mb-0 pt-4 border-t border-sl-line text-[0.875rem] leading-[1.5] text-sl-muted"
        >{{ messages[account.provider] }}</p>
      </li>
    </ul>

    <p class="mt-5" :class="note">
      Claude isn't available yet. Anthropic doesn't let other apps use Claude subscriptions.
    </p>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { SettingsAPI, errorMessage, type AiAccount } from '../services/api'
import { card, outlineBtn, quietBtn, note } from '../styles'

withDefaults(
  defineProps<{
    /** The card titles' heading level, to sit under the page's own headings. */
    headingTag?: 'h2' | 'h3'
  }>(),
  { headingTag: 'h3' }
)

const accounts = ref<AiAccount[]>([])
const loading = ref(true)
const loadError = ref('')
const busy = reactive<Record<string, boolean>>({})
const messages = reactive<Record<string, string>>({})

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    accounts.value = await SettingsAPI.listAiAccounts()
  } catch (error) {
    loadError.value = errorMessage(error, "We couldn't load your AI accounts. Check your connection and try again.")
  } finally {
    loading.value = false
  }
}

async function connect(account: AiAccount) {
  busy[account.provider] = true
  messages[account.provider] = ''
  try {
    await SettingsAPI.connectAiAccount(account.provider)
    // Once connecting works it may hand off elsewhere; for now, re-read.
    await load()
  } catch (error) {
    messages[account.provider] = errorMessage(error, `Connecting ${account.name} isn't set up yet.`)
  } finally {
    busy[account.provider] = false
  }
}

async function disconnect(account: AiAccount) {
  busy[account.provider] = true
  messages[account.provider] = ''
  try {
    await SettingsAPI.disconnectAiAccount(account.provider)
    account.connected = false
    account.account_email = null
  } catch (error) {
    messages[account.provider] = errorMessage(error, `We couldn't disconnect ${account.name}. Try again.`)
  } finally {
    busy[account.provider] = false
  }
}

onMounted(load)
</script>
