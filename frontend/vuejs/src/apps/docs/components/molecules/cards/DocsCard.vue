<!--
  A docs card, drawn like the homepage's product panels (Frame): a flat
  surface, one hairline, a soft drop. An optional `meta` slot sits beside the
  title, muted, like a panel row's status.
-->
<template>
  <div class="docs-card lit-box">
    <div v-if="title || $slots.meta" class="docs-card__head">
      <h3 v-if="title" class="docs-card__title">{{ title }}</h3>
      <span v-if="$slots.meta" class="docs-card__meta"><slot name="meta"></slot></span>
    </div>
    <div class="docs-card__body">
      <slot></slot>
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  title?: string
}>()
</script>
