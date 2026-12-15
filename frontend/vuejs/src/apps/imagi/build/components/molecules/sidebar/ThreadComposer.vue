<!--
  ThreadComposer.vue — talking to one thread directly.

  Threads are dispatched by the coordinator, but the user can step into one and
  steer it: what they type here is the thread's next turn, the same as a
  follow-up the coordinator would forward. Mid-run it waits behind the current
  run (shown as a queued row, cancellable); otherwise it starts the thread
  again on its own copy of the project, and the thread's ending reports back
  to the coordinator as usual.

  It wears the coordinator's own composer (AgentComposer), so the two look
  and work the same. The thread's model and reasoning are its own: changing
  them here changes this thread only.
-->
<template>
  <!-- A discarded or archived thread has no copy of the project left to
       work in, so there is nothing to steer. -->
  <div v-if="!canSteer" class="px-2 pt-1 pb-3">
    <div class="rounded-[14px] border border-[color:var(--fm-panel-line)] bg-[color:var(--fm-panel)] px-3.5 py-3">
      <p class="text-[13px] leading-snug text-sl-muted">
        {{ lockedNote }}
      </p>
      <!-- Ink primary, the composer's send recipe -->
      <button
        type="button"
        class="iw-btn iw-press mt-2.5 w-full"
        @click="emit('back')"
      >
        {{ backLabel }}
      </button>
    </div>
  </div>

  <!-- The coordinator's composer, as is: microphone, send arrow, model and
       reasoning, usage. Keyed by thread, so a draft belongs to the thread it
       was typed in. -->
  <AgentComposer
    v-else
    :key="instance.id"
    :instance="instance"
    :submit="send"
    :placeholder="placeholder"
    queued-note="Queued — the thread reads it when this step finishes"
    @stop="store.abortInstanceRun(instance.id)"
  >
    <!-- A run that died: the one-tap way to pick the job back up, from where
         it stopped. Typing instead also works, and says how to carry on.
         A quiet red row, with the ink pill as the way back. -->
    <div
      v-if="instance.reviewStatus === 'failed' && !instance.isProcessing"
      class="flex items-center gap-2 rounded-xl px-3 py-1.5 mb-1.5 border border-[color:color-mix(in_srgb,var(--sl-bad)_22%,transparent)] bg-[color:color-mix(in_srgb,var(--sl-bad)_6%,transparent)]"
    >
      <span class="iw-status iw-status--bad shrink-0" aria-hidden="true"></span>
      <p class="flex-1 min-w-0 text-[12.5px] font-medium text-sl-text">
        This thread stopped before finishing.
      </p>
      <button
        type="button"
        class="iw-btn iw-btn--sm iw-press shrink-0"
        @click="retry"
      >
        Try again
      </button>
    </div>
  </AgentComposer>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useAgentStore } from '../../../stores/agentStore'
import AgentComposer from '../chat/AgentComposer.vue'
import type { AgentInstance } from '../../../types/services'

const props = withDefaults(
  defineProps<{
    instance: AgentInstance
    /** What the way out says when the thread cannot be steered. */
    backLabel?: string
  }>(),
  { backLabel: 'Back to threads' }
)

const emit = defineEmits<{ (e: 'back'): void }>()

const store = useAgentStore()

const canSteer = computed(
  () => !props.instance.archivedAt && props.instance.reviewStatus !== 'dismissed'
)

const lockedNote = computed(() =>
  props.instance.archivedAt
    ? 'This thread is archived. Ask the coordinator for anything new and it will start a fresh thread.'
    : 'This thread’s work was discarded, so it has nothing left to work on. Ask the coordinator and it will start a fresh thread.'
)

/** The box says the one thing that is new here: you can steer this thread. */
const placeholder = computed(() => {
  if (props.instance.isProcessing) return 'Steer this thread — it reads this when the current step finishes…'
  switch (props.instance.reviewStatus) {
    case 'input': return 'Answer this thread, or steer it somewhere else…'
    case 'failed': return 'Steer this thread — tell it how to carry on…'
    default: return 'Steer this thread…'
  }
})

function retry() {
  if (props.instance.conversationId != null) store.retryTask(props.instance.conversationId)
}

/** The thread's next turn. Mid-run it waits behind the run. */
function send(text: string) {
  store.steerThread(props.instance.id, text)
}
</script>
