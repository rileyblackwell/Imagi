<!-- The hairline "or" between the other ways to sign in and the username and
     password form. -->
<template>
  <div class="flex items-center gap-4" role="separator" aria-label="or">
    <span class="h-px flex-1 bg-sl-line" aria-hidden="true"></span>
    <span class="text-[0.8125rem] font-medium text-sl-muted" aria-hidden="true">{{ label }}</span>
    <span class="h-px flex-1 bg-sl-line" aria-hidden="true"></span>
  </div>
</template>

<script setup lang="ts">
withDefaults(defineProps<{ label?: string }>(), { label: 'or' })
</script>
