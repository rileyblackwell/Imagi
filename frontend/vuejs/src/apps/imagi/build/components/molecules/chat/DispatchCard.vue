<!--
  DispatchCard.vue — a thread, as the coordinator's chat shows it.

  One card per thread, and it is the whole of what the coordinator says about
  that thread, from kickoff to sign-off: the same slim ThreadCard the Threads
  tab shows, so a thread looks the same wherever it appears. When the work
  lands, the same card turns Finished and its dropdown holds the thread's own
  summary of what changed. Nothing arrives below as a second telling.

  A failed card offers Retry, and Discard in its dropdown. A run that died is
  never retried on its own: the reader decides.
-->
<template>
  <ThreadCard
    class="dispatch-card"
    :instance="instance"
    :fallback-title="title"
    @open="emit('open')"
    @retry="emit('retry')"
    @dismiss="emit('dismiss')"
  />
</template>

<script setup lang="ts">
import type { AgentInstance } from '../../../types/services'
import ThreadCard from '../common/ThreadCard.vue'

withDefaults(defineProps<{
  /** The task's title from the transcript: what the card shows in the
   *  window before the store has loaded the thread. */
  title: string
  /** The live thread behind this card, when the store knows about it. */
  instance?: AgentInstance | null
}>(), { instance: null })

const emit = defineEmits<{
  /** Go to this thread */
  (e: 'open'): void
  /** Run this failed thread again: the user's call, never the card's */
  (e: 'retry'): void
  /** Discard this failed thread, freeing what its run was holding */
  (e: 'dismiss'): void
}>()
</script>
