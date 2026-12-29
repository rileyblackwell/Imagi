<!--
  MessageBubble.vue — one message in a chat, the way a phone's messages app
  shows it.

  The "Dawn" look: the person's own words sit on the right on a soft wash of
  the nav bar's dawn colours; what the agent says sits on the left on a quiet
  grey. The colours are the --iw-bubble-* tokens (styles/workspace.css), so
  dark mode swaps in their dusk versions. The side and the colour say who is
  talking, so the bubble carries no avatar and no name. The corner nearest the
  speaker is tucked in, the way a message's tail points back at whoever sent it.

  Shared by the coordinator's chat and a thread's chat, so both read as the
  same kind of conversation. Long unbroken strings (addresses, links) wrap
  instead of widening the chat.
-->
<template>
  <div
    :class="[
      'message-bubble min-w-0 px-[18px] py-[13px] text-sl-text [overflow-wrap:anywhere]',
      mine
        ? 'message-bubble--mine self-end max-w-[88%] rounded-[24px_24px_8px_24px]'
        : 'message-bubble--theirs self-start max-w-[92%] rounded-[24px_24px_24px_8px]',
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

<style scoped>
.message-bubble--mine { background: var(--iw-bubble-you); }
.message-bubble--theirs { background: var(--iw-bubble-agent); }
</style>
