<!--
  A numbered step on a hairline. The number sits quietly beside the title, as
  on the homepage's step line (01 Build).
-->
<template>
  <section class="docs-step">
    <p class="docs-step__num">{{ number }}</p>
    <div class="min-w-0">
      <h3 class="docs-step__title">{{ title }}</h3>
      <div class="docs-step__body">
        <slot></slot>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
defineProps<{
  number: string | number
  title: string
}>()
</script>
