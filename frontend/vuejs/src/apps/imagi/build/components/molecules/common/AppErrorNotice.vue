<!--
  AppErrorNotice.vue — something in the app the user is building broke.

  Sits over the bottom of the preview. It says what broke and asks: Fix it
  starts Imagi on it, and nothing starts before that. Once pressed it says
  who is on it until the fix ends.
-->
<template>
  <div
    v-if="latest"
    class="absolute left-3 right-3 bottom-3 z-[6] flex flex-wrap items-center gap-2.5 py-2.5 pr-2.5 pl-3 rounded-2xl border border-sl-line-strong
      bg-sl-surface dark:bg-sl-surface-2 [box-shadow:var(--sl-card-shadow),0_16px_36px_-16px_rgba(0,0,0,0.3)]"
    role="alert"
    data-testid="app-error-notice"
  >
    <span class="grid place-items-center shrink-0 w-6 h-6" aria-hidden="true">
      <span
        v-if="asking"
        class="grid place-items-center w-6 h-6 rounded-full bg-[color:color-mix(in_srgb,var(--sl-bad)_14%,transparent)] text-sl-bad text-[0.6875rem]"
      ><i class="fas fa-exclamation"></i></span>
      <span v-else class="iw-live"></span>
    </span>
    <div class="flex-1 min-w-[9rem]">
      <p class="text-[0.8125rem] font-semibold text-sl-text">{{ title }}</p>
      <p class="text-[0.75rem] leading-[1.4] text-sl-muted" data-testid="app-error-note">{{ note }}</p>
      <p
        class="truncate [font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace] text-[0.6875rem] text-sl-muted"
        :title="errorSummary(latest)"
      >{{ errorSummary(latest) }}</p>
    </div>
    <div class="flex items-center gap-2 ml-auto">
      <button
        v-if="asking"
        type="button"
        class="btn btn--sm"
        :disabled="busy"
        :aria-busy="busy"
        @click="emit('fix')"
      >Fix it</button>
      <button
        type="button"
        class="btn btn--icon btn--sm"
        title="Dismiss"
        aria-label="Dismiss"
        @click="emit('dismiss')"
      >
        <i class="fas fa-times"></i>
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { errorSummary, type AppErrorDto } from '../../../services/appErrorService'

const props = defineProps<{
  /** The errors to show: all waiting, or all being fixed. */
  errors: AppErrorDto[]
  /** Fix it was pressed and the answer isn't in yet. */
  busy?: boolean
  /** Why the last press started nothing. */
  problem?: string
}>()

const emit = defineEmits<{ (e: 'fix'): void; (e: 'dismiss'): void }>()

const latest = computed(() => props.errors[props.errors.length - 1])
const asking = computed(() => latest.value?.state === 'waiting')
const several = computed(() => props.errors.length > 1)

const title = computed(() => {
  if (!asking.value) return 'Imagi is fixing something in your app'
  return several.value ? `${props.errors.length} things broke in your app` : 'Something broke in your app'
})
const note = computed(() => {
  if (!asking.value) {
    return latest.value?.to === 'thread'
      ? 'The thread that just changed this part is on it.'
      : 'The coordinator is getting it fixed.'
  }
  return props.problem || `Want Imagi to fix ${several.value ? 'them' : 'it'}? That uses your AI, so it waits for you.`
})
</script>
