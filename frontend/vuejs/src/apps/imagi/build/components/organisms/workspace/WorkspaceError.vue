<template>
  <div class="flex-1 flex flex-col h-full overflow-hidden relative z-10">
    <div class="flex flex-col items-center justify-center h-full p-6 sm:p-12 text-center">
      <!-- One flat panel: a hairline, a soft drop, the words and two pills -->
      <div class="iw-card relative max-w-md w-full px-6 py-7 sm:px-8">
        <h2 class="text-[1.25rem] font-semibold tracking-[-0.01em] text-sl-text mb-2">Something went wrong</h2>
        <p class="text-[0.875rem] text-sl-muted mb-6 leading-relaxed [overflow-wrap:anywhere]">{{ error }}</p>

        <div class="flex flex-col sm:flex-row gap-2 justify-center">
          <router-link
            to="/imagi/projects"
            class="iw-btn iw-press !min-h-9 !px-5"
          >
            <span>Go to Dashboard</span>
          </router-link>
          <button
            @click="$emit('retry')"
            class="iw-btn iw-btn--quiet iw-press !min-h-9 !px-5"
          >
            Retry
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{ error: string | null | undefined }>()
</script>
