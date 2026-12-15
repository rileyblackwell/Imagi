<!--
  ThreadSwatch.vue — a thread's painted colour, as a small rounded tile.

  The Desk design gives every thread one of Frame's painted palettes so a
  job is recognisable at a glance wherever it shows. Size and radius come
  from the parent's classes; this only paints. Decorative: the job's name
  always sits beside it.
-->
<template>
  <span :class="['thread-swatch', `thread-swatch--${art}`]" :data-art="art" aria-hidden="true"></span>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { threadArt } from '../../../utils/threadArt'

const props = defineProps<{ seed: string | number | null | undefined }>()

const art = computed(() => threadArt(props.seed))
</script>

<style scoped>
.thread-swatch {
  display: block;
  flex: none;
  box-shadow: inset 0 0 0 1px rgba(20, 20, 20, 0.06);
}
.thread-swatch--dawn { background: linear-gradient(120deg, #ffb48f, #b9a8ff 60%, #ffd36e); }
.thread-swatch--sky { background: linear-gradient(120deg, #9ed0ff, #bfe8cf 60%, #e2d5ff); }
.thread-swatch--peach { background: linear-gradient(120deg, #ffd9a8, #ff9f86 60%, #f7b6d0); }
.thread-swatch--lilac { background: linear-gradient(120deg, #c6b8ff, #a9d8ff 60%, #c9f0d8); }

.dark .thread-swatch { box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.08); }
.dark .thread-swatch--dawn { background: linear-gradient(120deg, #a5583f, #5b4aa3 60%, #8a6a2c); }
.dark .thread-swatch--sky { background: linear-gradient(120deg, #2f6696, #2e6b4c 60%, #574a9a); }
.dark .thread-swatch--peach { background: linear-gradient(120deg, #94652d, #9a4a36 60%, #7a3a58); }
.dark .thread-swatch--lilac { background: linear-gradient(120deg, #5a4aa8, #2f6696 60%, #2e6b4c); }
</style>
