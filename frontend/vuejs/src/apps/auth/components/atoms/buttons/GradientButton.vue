<!-- The form's submit: a full-width ink pill (black in light, white in dark),
     styled by .af-btn in apps/auth/styles/auth-frame.css. The name is kept
     from before Frame so nothing that imports it changes. -->
<template>
  <button
    :id="id"
    :type="type"
    :disabled="disabled || loading"
    class="af-btn af-btn--ink"
  >
    <span v-if="loading" class="inline-flex items-center justify-center gap-2">
      <i class="fas fa-circle-notch fa-spin text-[13px]" aria-hidden="true"></i>
      <span>{{ loadingText }}</span>
    </span>
    <span v-else><slot></slot></span>
  </button>
</template>

<script setup>
import '@/apps/auth/styles/auth-frame.css'

defineProps({
  id: {
    type: String,
    default: undefined
  },
  type: {
    type: String,
    default: 'button'
  },
  disabled: {
    type: Boolean,
    default: false
  },
  loading: {
    type: Boolean,
    default: false
  },
  loadingText: {
    type: String,
    default: 'Loading...'
  }
})
</script>
