<!--
  MessageBubble.vue — one message in a chat, the way a phone's messages app
  shows it.

  The "Sky" look: the person's own words sit on the right on a soft sky
  blue; what the agent says sits on the left on a cool light grey. Both use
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
/* "Sky". The person gets a soft sky blue that deepens a touch toward the
   bottom, the way light falls on a real bubble; the agent gets a cool light
   grey with a hairline so it holds its shape on a white page. No drop
   shadow. Inter for the message text. */
.message-bubble {
  font-family: 'Inter', ui-sans-serif, system-ui, -apple-system, 'Segoe UI', sans-serif;
  letter-spacing: -0.006em;
}

.message-bubble--mine {
  background: linear-gradient(180deg, #d9ecff 0%, #c9e2ff 100%);
  color: #141414;
}

.message-bubble--theirs {
  background: #f2f2f4;
  color: var(--sl-text);
  box-shadow: inset 0 0 0 1px rgba(20, 20, 40, 0.035);
}

:global(.dark) .message-bubble--mine {
  background: linear-gradient(180deg, #25588f 0%, #1d4775 100%);
  color: #ffffff;
}

:global(.dark) .message-bubble--theirs {
  background: #26262b;
  color: var(--sl-text);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.04);
}
</style>
