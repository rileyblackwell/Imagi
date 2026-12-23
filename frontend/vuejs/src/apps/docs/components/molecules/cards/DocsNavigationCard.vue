<!--
  "Read next" link: a docs card (Frame panel) whose hairline darkens on hover.
-->
<template>
  <router-link :to="to" class="docs-card lit-box docs-card--link">
    <span class="docs-card__title block">{{ title }}</span>
    <span class="block text-pretty">{{ description }}</span>
  </router-link>
</template>

<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'

defineProps<{
  to: RouteLocationRaw
  title: string
  description: string
}>()
</script>
