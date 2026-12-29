<!--
  Docs page masthead in the Frame look: a quiet sentence-case label, the page
  title and its lede, straight on a painted frame. Each page takes one of the
  four daylight palettes.
-->
<template>
  <header class="docs-header fm-art fm-art--words on-paint lit-box" :class="`fm-art--${tone}`">
    <p class="sl-eyebrow">{{ badgeText }}</p>

    <h1 class="docs-title">
      {{ title }}
    </h1>

    <p class="sl-lede">
      {{ description }}
    </p>
  </header>
</template>

<script setup lang="ts">
withDefaults(
  defineProps<{
    title: string
    description: string
    badgeText?: string
    tone?: 'dawn' | 'sky' | 'peach' | 'lilac'
  }>(),
  { badgeText: 'Documentation', tone: 'dawn' }
)
</script>

<style scoped>
/* The masthead's rise: keyframes stay in CSS (scoped names are hashed). */
.docs-header {
  animation: docs-header-rise 0.8s var(--app-ease) both;
}

@keyframes docs-header-rise {
  from {
    opacity: 0;
    transform: translateY(16px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .docs-header {
    animation: none;
  }
}
</style>
