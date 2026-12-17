<!--
  MessageBubble.vue — one message in a chat, the way a phone's messages app
  shows it.

  Both bubbles wear Frame's painted colours, the same soft light as the home
  page's art. The person's own words sit on the right on a lilac-to-sky
  wash; what the agent says sits on the left on a warm peach tint. Text stays
  ink in light mode and light in dark mode, so it reads well on both. The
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
/* Frame's painted light (frame.css --fm-art-*): lilac into sky for the
   person, a warm peach tint for the agent. Dark mode uses the deeper
   versions of the same colours, with light text. */
.message-bubble--mine {
  background: linear-gradient(135deg, #cbbdff 0%, #b5dbff 100%);
  color: #141414;
  box-shadow: 0 1px 2px rgba(60, 40, 120, 0.08);
}

.message-bubble--theirs {
  background: #fff0e8;
  color: var(--sl-text);
  box-shadow: inset 0 0 0 1px rgba(255, 159, 134, 0.22);
}

:global(.dark) .message-bubble--mine {
  background: linear-gradient(135deg, #4a3d8c 0%, #234f7a 100%);
  color: #ffffff;
  box-shadow: none;
}

:global(.dark) .message-bubble--theirs {
  background: rgba(255, 159, 134, 0.13);
  color: var(--sl-text);
  box-shadow: inset 0 0 0 1px rgba(255, 159, 134, 0.18);
}
</style>
