<!--
  DeployButton.vue - one-click deploy from the preview toolbar.

  A pill that opens a small panel: the name the app's web address will use,
  a Deploy button, and where the app stands (going online, live with its
  address, or what went wrong). While deploying isn't switched on for Imagi
  the panel says so and the button stays off.
-->
<template>
  <div ref="root" class="relative shrink-0">
    <button
      type="button"
      data-testid="deploy-button"
      class="inline-flex items-center gap-[0.4375rem] h-[1.875rem] px-3.5 rounded-full border
        text-[0.75rem] font-semibold whitespace-nowrap
        transition-[border-color,background-color,opacity] duration-200 motion-reduce:transition-none
        focus-visible:![outline:none] focus-visible:[box-shadow:var(--iw-focus-ring)]"
      :class="state === 'live' || state === 'deploying'
        ? 'pl-3 border-[color:var(--fm-panel-line)] bg-transparent text-sl-text hover:border-sl-line-strong hover:bg-[color:var(--fm-panel-tint)]'
        : 'border-transparent bg-[color:var(--fm-ink)] text-[color:var(--fm-on-ink)] hover:opacity-[0.86]'"
      :aria-expanded="open"
      aria-haspopup="dialog"
      :title="pillTitle"
      @click="toggle"
    >
      <span v-if="state === 'live'" class="inline-block w-[0.4375rem] h-[0.4375rem] rounded-full bg-sl-ok" aria-hidden="true"></span>
      <span v-else-if="state === 'deploying'" class="inline-block w-[0.4375rem] h-[0.4375rem] rounded-full bg-sl-work animate-pulse" aria-hidden="true"></span>
      <span>{{ pillLabel }}</span>
    </button>

    <div
      v-if="open"
      data-testid="deploy-panel"
      class="absolute z-20 top-[calc(100%+0.375rem)] right-0 w-72 max-w-[calc(100vw-1.5rem)] p-4 rounded-[14px] border border-[color:var(--fm-panel-line)] bg-[color:var(--fm-panel)]
        [box-shadow:var(--iw-card-shadow)]"
      role="dialog"
      aria-label="Put your app online"
      @keydown.esc.stop="open = false"
    >
      <p class="mb-1 text-[0.875rem] font-semibold text-sl-text">Put your app online</p>

      <p v-if="loading && !info" class="text-[0.8125rem] text-sl-muted">Checking…</p>
      <p v-else-if="loadError" class="text-[0.8125rem] text-sl-bad" data-testid="deploy-load-error">{{ loadError }}</p>

      <template v-else-if="info">
        <!-- Live: the address, to open or copy. -->
        <div v-if="state === 'live' && deployment?.url" class="mb-3" data-testid="deploy-live">
          <p class="text-[0.75rem] text-sl-muted mb-1">Your app is live at</p>
          <a
            :href="deployment.url"
            target="_blank"
            rel="noopener noreferrer"
            class="block truncate text-[0.8125rem] font-medium text-sl-text underline decoration-sl-line-strong underline-offset-2 hover:decoration-sl-text"
          >{{ displayUrl }}</a>
          <button
            type="button"
            class="mt-1.5 text-[0.75rem] text-sl-muted hover:text-sl-text"
            @click="copyUrl"
          >{{ copied ? 'Copied' : 'Copy address' }}</button>
        </div>

        <p v-else-if="state === 'deploying'" class="mb-3 text-[0.8125rem] text-sl-text" aria-live="polite" data-testid="deploy-working">
          Putting your app online. This can take a few minutes.
        </p>

        <p v-else-if="state === 'failed'" class="mb-3 text-[0.8125rem] text-sl-bad" data-testid="deploy-failed">
          {{ deployment?.message || "Your app didn't go online. Please try again." }}
        </p>

        <p v-else class="mb-3 text-[0.8125rem] text-sl-muted">
          Your app gets its own web address that anyone can visit.
        </p>

        <label class="block text-[0.75rem] text-sl-muted mb-1" for="deploy-site-name">Site name</label>
        <input
          id="deploy-site-name"
          v-model="siteName"
          data-testid="deploy-site-name"
          type="text"
          autocomplete="off"
          spellcheck="false"
          maxlength="40"
          :disabled="!info.available || state === 'deploying' || starting"
          class="w-full h-8 px-3 rounded-full border border-[color:var(--fm-panel-line)] bg-[color:var(--fm-panel-tint)] text-[0.8125rem] text-sl-text
            focus:border-sl-line-strong focus:outline-none disabled:opacity-60"
        />
        <p class="mt-1 text-[0.6875rem] text-sl-faint">Your web address starts with this name.</p>

        <p v-if="!info.available" class="mt-3 text-[0.75rem] text-sl-muted" data-testid="deploy-not-available">
          {{ info.message || "One-click deploy isn't switched on yet. It's coming soon." }}
        </p>
        <p v-if="startError" class="mt-3 text-[0.75rem] text-sl-bad" data-testid="deploy-start-error" aria-live="polite">{{ startError }}</p>

        <button
          type="button"
          data-testid="deploy-start"
          class="iw-btn iw-press mt-3 w-full"
          :disabled="!canStart"
          @click="startDeploy"
        >{{ startLabel }}</button>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  DeployService,
  DeployUnavailableError,
  type DeployStatus,
} from '../../../services/deployService'

const props = defineProps<{ projectId: string }>()

/** How often to check on a deploy that's under way. */
const POLL_MS = 5000

const root = ref<HTMLElement | null>(null)
const open = ref(false)
const info = ref<DeployStatus | null>(null)
const loading = ref(false)
const loadError = ref('')
const siteName = ref('')
const starting = ref(false)
const startError = ref('')
const copied = ref(false)
let pollTimer: ReturnType<typeof setTimeout> | null = null
let unmounted = false

const deployment = computed(() => info.value?.deployment ?? null)
const state = computed(() => deployment.value?.status ?? 'none')

const pillLabel = computed(() => {
  if (state.value === 'live') return 'Live'
  if (state.value === 'deploying') return 'Deploying'
  return 'Deploy'
})
const pillTitle = computed(() =>
  state.value === 'live' ? 'Your app is online' : 'Put your app online',
)
const displayUrl = computed(() => (deployment.value?.url ?? '').replace(/^https:\/\//, '').replace(/\/$/, ''))

const startLabel = computed(() => {
  if (starting.value) return 'Starting…'
  if (state.value === 'deploying') return 'Deploying…'
  if (state.value === 'live') return 'Update the live app'
  if (state.value === 'failed') return 'Try again'
  return 'Deploy'
})

const validName = computed(() => /^[a-z0-9](?:[a-z0-9-]{1,38}[a-z0-9])$/.test(siteName.value.trim()))
const canStart = computed(() =>
  !!info.value?.available && !starting.value && state.value !== 'deploying' && validName.value,
)

function schedulePoll() {
  if (pollTimer) clearTimeout(pollTimer)
  pollTimer = null
  if (unmounted || state.value !== 'deploying') return
  pollTimer = setTimeout(() => { void load() }, POLL_MS)
}

async function load() {
  loading.value = true
  try {
    const next = await DeployService.status(props.projectId)
    info.value = next
    loadError.value = ''
    // Keep what the person typed; fill the field only when it's empty.
    if (!siteName.value) siteName.value = next.deployment?.siteName || next.siteName
  } catch {
    if (!info.value) loadError.value = "Couldn't check on deploying just now."
  } finally {
    loading.value = false
    schedulePoll()
  }
}

async function startDeploy() {
  if (!canStart.value || !info.value) return
  starting.value = true
  startError.value = ''
  const name = siteName.value.trim()
  try {
    const started = await DeployService.start(props.projectId, name)
    info.value = { ...info.value, deployment: started }
  } catch (error) {
    if (error instanceof DeployUnavailableError) {
      info.value = { ...info.value, available: false, message: error.message }
    } else {
      startError.value = error instanceof Error ? error.message : "Your app couldn't go online just now."
    }
  } finally {
    starting.value = false
    schedulePoll()
  }
}

async function copyUrl() {
  const url = deployment.value?.url
  if (!url) return
  try {
    await navigator.clipboard.writeText(url)
    copied.value = true
    setTimeout(() => { copied.value = false }, 1500)
  } catch {
    // Copying isn't allowed here; the address is still there to select.
  }
}

function toggle() {
  open.value = !open.value
  if (open.value) void load()
}

function onDocMouseDown(e: MouseEvent) {
  if (open.value && root.value && !root.value.contains(e.target as Node)) open.value = false
}

watch(() => props.projectId, () => {
  info.value = null
  siteName.value = ''
  startError.value = ''
  void load()
})

onMounted(() => {
  document.addEventListener('mousedown', onDocMouseDown)
  void load()
})

onBeforeUnmount(() => {
  unmounted = true
  if (pollTimer) clearTimeout(pollTimer)
  document.removeEventListener('mousedown', onDocMouseDown)
})
</script>
