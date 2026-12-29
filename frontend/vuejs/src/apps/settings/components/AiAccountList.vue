<!-- The AI accounts a person can build with, one row each: ChatGPT today
     (Gemini comes next). Used by the Connect your AI screen and by Settings,
     so both always show the same, live state from the server.

     Each row names the account, says what it uses, and shows Connected, Not
     connected or Coming soon. Connect opens ChatGPT's own sign-in page; after
     it, the server sends the browser back with ?chatgpt=connected or
     ?chatgpt=error&reason=..., which the row turns into one plain sentence.
     Connected accounts get a quiet Disconnect. Claude is named underneath,
     with why it can't be connected. -->
<template>
  <!-- One panel in the Frame look (ai-accounts.css): a row per account split
       by hairlines, the name and what it uses on the left, its status and
       buttons on the right. The page may put its own title in the panel
       (the title slot). -->
  <div class="ai-accounts">
    <div :class="painted ? 'fm-art fm-art--dawn fm-art--close lit-box' : undefined">
    <div class="ai-accounts__panel" :class="{ 'lit-box': !painted }">
      <slot name="title" />

      <!-- Loading: two quiet placeholder rows, never a spinner -->
      <div v-if="loading" class="ai-accounts__rows" role="status" aria-live="polite">
        <span class="sr-only">Loading your AI accounts…</span>
        <div v-for="n in 2" :key="n" class="ai-accounts__row" aria-hidden="true">
          <div class="min-w-0 flex-1">
            <div class="ai-accounts__ph w-28"></div>
            <div class="ai-accounts__ph ai-accounts__ph--soft mt-2.5 w-60 max-w-full"></div>
          </div>
        </div>
      </div>

      <div v-else-if="loadError" class="ai-accounts__rows">
        <div class="ai-accounts__row">
          <p class="m-0 min-w-0 flex-1 text-sl-text" role="alert">{{ loadError }}</p>
          <button type="button" class="btn btn--second btn--sm" @click="load">Try again</button>
        </div>
      </div>

      <ul v-else class="ai-accounts__rows m-0 p-0 list-none">
        <li
          v-for="account in accounts"
          :key="account.provider"
          class="ai-account ai-accounts__row"
          :data-provider="account.provider"
        >
          <div class="ai-account__main">
            <component :is="headingTag" class="ai-account__name">
              {{ account.name }}
            </component>
            <p class="ai-account__line">{{ account.note }}</p>
            <p v-if="account.connected && account.account_email" class="ai-account__line">
              Connected as <span class="text-[color:var(--aa-text)]">{{ account.account_email }}</span>
            </p>
            <p v-if="account.connected && account.plan_enabled === false" class="ai-account__plan-off ai-account__line">
              Imagi can't use your plan yet. Connect again and allow plan use.
            </p>
            <p v-if="!account.connected && !account.available" class="ai-account__soon ai-account__line">
              Connecting {{ account.name }} isn't open yet. You can still look around.
            </p>
          </div>

          <div class="ai-account__side">
            <span class="ai-account__status" :class="{ 'is-ok': account.connected }">{{ statusLabel(account) }}</span>
            <button
              v-if="account.connected && account.plan_enabled === false && account.available"
              type="button"
              class="btn btn--sm"
              :disabled="busy[account.provider]"
              :aria-busy="busy[account.provider] || undefined"
              @click="connect(account)"
            >
              Connect again
            </button>
            <button
              v-if="account.connected"
              type="button"
              class="btn btn--second btn--sm"
              :disabled="busy[account.provider]"
              :aria-busy="busy[account.provider] || undefined"
              @click="disconnect(account)"
            >
              {{ busy[account.provider] ? 'Disconnecting…' : 'Disconnect' }}
            </button>
            <button
              v-else-if="account.available"
              type="button"
              class="btn btn--sm"
              :disabled="busy[account.provider]"
              :aria-busy="busy[account.provider] || undefined"
              :aria-describedby="messages[account.provider] ? `ai-account-${account.provider}-message` : undefined"
              @click="connect(account)"
            >
              {{ busy[account.provider] ? 'Connecting…' : `Connect ${account.name}` }}
            </button>
          </div>

          <p
            v-if="messages[account.provider]"
            :id="`ai-account-${account.provider}-message`"
            role="status"
            class="ai-account__message"
          >{{ messages[account.provider] }}</p>
        </li>
      </ul>
    </div>
    </div>

    <p class="ai-accounts__foot" :class="note">
      Claude isn't available yet. Anthropic doesn't let other apps use Claude subscriptions.
    </p>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { SettingsAPI, errorMessage, type AiAccount, type AiConnectReturn } from '../services/api'
import { useAIAccountsStore } from '@/apps/imagi/build/stores/aiAccountsStore'
import { note } from '../styles'
import './ai-accounts.css'

const props = withDefaults(
  defineProps<{
    /** The card titles' heading level, to sit under the page's own headings. */
    headingTag?: 'h2' | 'h3'
    /** The page a sign-in comes back to. */
    returnTo?: AiConnectReturn
    /** Sit the panel in a painted frame, where it is the page's main thing. */
    painted?: boolean
  }>(),
  { headingTag: 'h3', returnTo: '/imagi/connect', painted: false }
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
