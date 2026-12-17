<!--
  MessageBubble.vue — one message in a chat, the way a phone's messages app
  shows it.

  The person's own words sit on the right in ink (Frame's ink, the colour of
  the main button); what the agent says sits on the left in a soft grey (the chip hover
  grey, which holds against both the light and the dark canvas). The
  side and the colour say who is talking, so the bubble carries no avatar and
  no name. The corner nearest the speaker is tucked in, the way a message's
  tail points back at whoever sent it.

  Shared by the coordinator's chat and a thread's chat, so both read as the
  same kind of conversation. Long unbroken strings (addresses, links) wrap
  instead of widening the chat.
-->
<template>
  <div
    :class="[
      'message-bubble min-w-0 max-w-[85%] px-3.5 py-2.5 [overflow-wrap:anywhere]',
      mine
        ? 'message-bubble--mine self-end rounded-[18px_18px_6px_18px] bg-[color:var(--fm-ink)] text-[color:var(--fm-on-ink)]'
        : 'message-bubble--theirs self-start rounded-[18px_18px_18px_6px] bg-sl-chip-bg-hover text-sl-text',
    ]"
  >
    <slot />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{
  /** Who wrote it: the person using Imagi ('me'), or the agent ('agent'). */
  from?: 'me' | 'agent'
}>(), { from: 'agent' })

const mine = computed(() => props.from === 'me')
</script>
