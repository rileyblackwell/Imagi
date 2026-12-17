<!--
  MessageBubble.vue — one message in a chat, the way a phone's messages app
  shows it.

  The "Sky" look: the person's own words sit on the right on a soft sky
  blue; what the agent says sits on the left on Frame's light grey. Both use
  Inter for the words and ink text in light mode; dark mode swaps in deeper
  versions with light text, so it reads well on both. The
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
        ? 'message-bubble--mine self-end rounded-[18px_18px_6px_18px]'
        : 'message-bubble--theirs self-start rounded-[18px_18px_18px_6px]',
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
/* "Sky": flat fills, no shadow. The person gets a soft sky blue, the agent
   Frame's light chip grey. Inter for the message text. */
.message-bubble {
  font-family: 'Inter', ui-sans-serif, system-ui, -apple-system, 'Segoe UI', sans-serif;
}

.message-bubble--mine {
  background: #cfe6ff;
  color: #141414;
}

.message-bubble--theirs {
  background: #f3f3f3;
  color: var(--sl-text);
}

:global(.dark) .message-bubble--mine {
  background: #1f4a78;
  color: #ffffff;
}

:global(.dark) .message-bubble--theirs {
  background: #26262b;
  color: var(--sl-text);
}
</style>
