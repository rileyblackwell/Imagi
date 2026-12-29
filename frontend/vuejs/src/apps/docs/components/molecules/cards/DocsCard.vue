<!--
  A short point in the docs: a title and its words with no box, like the
  columns under the homepage's frames. An optional `meta` slot sits beside the
  title, muted, like a panel row's status.
-->
<template>
  <div class="docs-card">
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
