<!--
  ImagiLogo.vue - Standardized logo component

  The "Painted Dot" wordmark (ImagiWordmark.vue, which documents the look)
  as a link, home by default. The link carries the brand name for assistive
  tech, since the word itself is hidden from it.
-->
<template>
  <router-link :to="to" class="flex items-center" aria-label="Imagi">
    <ImagiWordmark :size="size" />
  </router-link>
</template>

<script setup lang="ts">
import ImagiWordmark from './ImagiWordmark.vue'

defineProps({
  /**
   * Link destination
   */
  to: {
    type: [String, Object],
    default: '/'
  },
  /**
   * Size variant
   */
  size: {
    type: String,
    default: 'md',
    validator: (value: string) => ['sm', 'md', 'lg', 'xl'].includes(value)
  }
})
</script>
