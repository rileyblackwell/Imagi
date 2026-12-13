<!-- One settings section: its heading, a one-line introduction, and its
     content below. -->
<template>
  <section :aria-labelledby="`${id}-title`" class="settings-section">
    <h2 :id="`${id}-title`" :class="sectionTitle">{{ title }}</h2>
    <p v-if="lede" :class="sectionLede">{{ lede }}</p>
    <div class="mt-7">
      <slot></slot>
    </div>
  </section>
</template>

<script setup lang="ts">
import { sectionTitle, sectionLede } from '../styles'

defineProps<{ id: string; title: string; lede?: string }>()
</script>
