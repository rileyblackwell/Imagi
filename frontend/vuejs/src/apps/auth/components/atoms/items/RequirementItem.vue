<!-- One line of the password checklist: a hollow ring until it is met, then
     the panels' green status dot (.af-req in apps/auth/styles/auth-frame.css). -->
<template>
  <div class="af-req" :class="{ 'af-req--met': checked }">
    <span class="af-req__dot" aria-hidden="true"></span>
    <span>{{ text }}</span>
  </div>
</template>

<script setup>
import '@/apps/auth/styles/auth-frame.css'

defineProps({
  checked: {
    type: Boolean,
    default: false
  },
  text: {
    type: String,
    required: true
  }
})
</script>
