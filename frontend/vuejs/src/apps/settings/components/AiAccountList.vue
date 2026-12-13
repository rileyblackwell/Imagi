<!-- The AI accounts a person can build with, one card each: ChatGPT today
     (Gemini comes next). Used by the Connect your AI screen and by Settings,
     so both always show the same, live state from the server.

     Each card names the account, says what it uses, and shows Connected, Not
     connected or Coming soon. Connect opens ChatGPT's own sign-in page; after
     it, the server sends the browser back with ?chatgpt=connected or
     ?chatgpt=error&reason=..., which the card turns into one plain sentence.
     Connected accounts get a quiet Disconnect. Claude is named underneath,
     with why it can't be connected. -->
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
                {{ statusLabel(account) }}
              </span>
            </div>
            <p class="mt-2 mb-0 text-[0.9375rem] leading-[1.5] text-sl-muted">{{ account.note }}</p>
            <p v-if="account.connected && account.account_email" class="mt-1 mb-0 text-[0.875rem] text-sl-muted">
              Connected as <span class="text-sl-text">{{ account.account_email }}</span>
            </p>
            <p v-if="account.connected && account.plan_enabled === false" class="ai-account__plan-off mt-1 mb-0 text-[0.875rem] text-sl-muted">
              Imagi can't use your plan yet. Connect again and allow plan use.
            </p>
            <p v-if="!account.connected && !account.available" class="ai-account__soon mt-1 mb-0 text-[0.875rem] text-sl-muted">
              Connecting {{ account.name }} isn't open yet. You can still look around.
            </p>
          </div>

          <div class="flex items-center gap-2">
            <button
              v-if="account.connected && account.plan_enabled === false && account.available"
              type="button"
              :class="outlineBtn"
              :disabled="busy[account.provider]"
              @click="connect(account)"
            >
              Connect again
            </button>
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
              v-else-if="account.available"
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
import { SettingsAPI, errorMessage, type AiAccount, type AiConnectReturn } from '../services/api'
import { useAIAccountsStore } from '@/apps/imagi/build/stores/aiAccountsStore'
import { card, outlineBtn, quietBtn, note } from '../styles'

const props = withDefaults(
  defineProps<{
    /** The card titles' heading level, to sit under the page's own headings. */
    headingTag?: 'h2' | 'h3'
    /** The page a sign-in comes back to. */
    returnTo?: AiConnectReturn
  }>(),
  { headingTag: 'h3', returnTo: '/imagi/connect' }
)

const aiAccounts = useAIAccountsStore()

/** What the server's ?chatgpt=error&reason=... means, in plain words. */
const REASONS: Record<string, string> = {
  declined: "ChatGPT wasn't connected because the sign-in was cancelled.",
  expired: 'That sign-in took too long or was already used. Try connecting again.',
  other_browser: 'Finish connecting in the same browser you started in. Try again here.',
  not_set_up: "Connecting ChatGPT isn't open yet.",
  failed: "We couldn't connect ChatGPT. Try again in a moment.",
}

function statusLabel(account: AiAccount): string {
  if (account.connected) return 'Connected'
  return account.available ? 'Not connected' : 'Coming soon'
}

/** Read and clear the result the server added to the address after a sign-in. */
function takeSignInResult() {
  if (typeof window === 'undefined') return
  const url = new URL(window.location.href)
  const result = url.searchParams.get('chatgpt')
  if (!result) return
  if (result === 'connected') {
    messages.openai = url.searchParams.get('plan') === 'off'
      ? "ChatGPT is connected, but plan use wasn't allowed, so Imagi can't build with it yet."
      : 'ChatGPT is connected.'
  } else {
    messages.openai = REASONS[url.searchParams.get('reason') ?? ''] ?? REASONS.failed ?? ''
  }
  for (const key of ['chatgpt', 'reason', 'plan']) url.searchParams.delete(key)
  window.history.replaceState(window.history.state, '', url.pathname + url.search + url.hash)
}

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
    const { authorize_url } = await SettingsAPI.connectAiAccount(account.provider, props.returnTo)
    if (authorize_url && /^https:\/\//.test(authorize_url)) {
      // Off to the provider's own sign-in page; it sends the browser back here.
      window.location.assign(authorize_url)
      return
    }
    await load()
    busy[account.provider] = false
  } catch (error) {
    messages[account.provider] = errorMessage(error, `Connecting ${account.name} isn't set up yet.`)
    busy[account.provider] = false
  }
}

async function disconnect(account: AiAccount) {
  busy[account.provider] = true
  messages[account.provider] = ''
  try {
    await SettingsAPI.disconnectAiAccount(account.provider)
    account.connected = false
    account.plan_enabled = false
    account.account_email = null
    // Keep the rest of the app (the Connect your AI step, the model menu) in step.
    void aiAccounts.fetchConnected(true)
  } catch (error) {
    messages[account.provider] = errorMessage(error, `We couldn't disconnect ${account.name}. Try again.`)
  } finally {
    busy[account.provider] = false
  }
}

onMounted(() => {
  takeSignInResult()
  void load()
})
</script>
