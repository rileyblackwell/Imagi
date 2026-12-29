<template>
  <Teleport to="body">
    <!-- The overlay fades; its two layers (backdrop and panel) also scale
         up from 95%. Reduced motion keeps only the end states. -->
    <Transition
      enter-active-class="[transition:opacity_0.2s_ease] [&>div]:[transition:transform_0.2s_ease,opacity_0.2s_ease] motion-reduce:[transition:none] motion-reduce:[&>div]:[transition:none]"
      leave-active-class="[transition:opacity_0.2s_ease] [&>div]:[transition:transform_0.2s_ease,opacity_0.2s_ease] motion-reduce:[transition:none] motion-reduce:[&>div]:[transition:none]"
      enter-from-class="opacity-0 [&>div]:[transform:scale(0.95)] [&>div]:opacity-0 motion-reduce:[&>div]:[transform:none]"
      leave-to-class="opacity-0 [&>div]:[transform:scale(0.95)] [&>div]:opacity-0 motion-reduce:[&>div]:[transform:none]"
      enter-to-class="opacity-100 [&>div]:[transform:scale(1)] [&>div]:opacity-100"
      leave-from-class="opacity-100 [&>div]:[transform:scale(1)] [&>div]:opacity-100"
    >
      <div v-if="isOpen" class="fixed inset-0 z-50 flex items-center justify-center p-4">
        <!-- Backdrop -->
        <div 
          class="absolute inset-0 bg-black/60 backdrop-blur-sm transition-opacity"
          @click="handleCancel"
        />

        <!-- Modal Panel -->
        <div 
          class="frame lit-box relative w-full max-w-md rounded-[20px] border border-[color:var(--sl-line)] bg-[color:var(--sl-surface)] text-sl-text overflow-hidden transform transition-all
            [box-shadow:0_1px_2px_rgba(0,0,0,0.06),0_30px_70px_-24px_rgba(0,0,0,0.45)]"
        >
          <!-- Header -->
          <div class="px-6 pt-5 pb-4">
            <div class="flex items-start gap-4">
              <!-- Title and Message -->
              <div class="flex-1 min-w-0 pt-0.5">
                <h3 class="text-[1.0625rem] font-semibold tracking-[-0.01em] mb-1 text-sl-text">
                  {{ options.title || defaultTitle }}
                </h3>
                <p class="text-[0.875rem] leading-relaxed text-sl-muted">
                  {{ options.message }}
                </p>
              </div>

              <!-- Close button -->
              <button
                type="button"
                class="w-8 h-8 -mr-2 -mt-1 inline-flex items-center justify-center rounded-full text-sl-faint hover:text-sl-text hover:bg-sl-chip-bg transition-colors duration-200 flex-shrink-0 focus-ring"
                @click="handleCancel"
                aria-label="Close"
              >
                <i class="fas fa-times text-sm"></i>
              </button>
            </div>
          </div>

          <!-- Footer / Actions -->
          <div class="px-6 pt-1 pb-5 flex items-center justify-end gap-2">
            <button
              type="button"
              class="iw-btn iw-btn--quiet iw-press !min-h-9 !px-4"
              @click="handleCancel"
              :disabled="isProcessing"
            >
              {{ options.cancelText || 'Cancel' }}
            </button>

            <button
              type="button"
              class="iw-btn iw-press !min-h-9 !px-4 min-w-[100px]"
              :class="confirmButtonClasses"
              @click="handleConfirm"
              :disabled="isProcessing"
            >
              <span v-if="isProcessing" class="inline-flex items-center gap-2">
                <i class="fas fa-spinner fa-spin text-xs"></i>
                <span>Processing...</span>
              </span>
              <span v-else class="inline-flex items-center gap-2">
                <span>{{ options.confirmText || 'Confirm' }}</span>
              </span>
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import type { ConfirmOptions } from '../../../types/composables'
// The Frame panel and pill (.frame, .iw-btn). Teleported out of the
// workspace root, and also opened from the projects page, so it brings them.
import '../../../styles/workspace.css'

interface Props {
  isOpen: boolean
  options: ConfirmOptions
}

const props = withDefaults(defineProps<Props>(), {
  isOpen: false,
  options: () => ({
    message: 'Are you sure?',
    type: 'info'
  })
})

const emit = defineEmits<{
  (e: 'confirm'): void
  (e: 'cancel'): void
}>()

const isProcessing = ref(false)

// Default title based on type
const defaultTitle = computed(() => {
  switch (props.options.type) {
    case 'danger':
      return 'Confirm Deletion'
    case 'warning':
      return 'Warning'
    case 'success':
      return 'Success'
    default:
      return 'Confirm Action'
  }
})

// The confirm pill: ink, the workspace's primary button, except that a
// destructive action stays red, so it never reads as the safe choice.
const confirmButtonClasses = computed(() => {
  return props.options.type === 'danger'
    ? '!bg-[color:var(--sl-bad)] !text-[color:var(--sl-bg)]'
    : ''
})

function handleConfirm() {
  if (isProcessing.value) return
  isProcessing.value = true
  emit('confirm')
  // Reset processing state after a short delay
  setTimeout(() => {
    isProcessing.value = false
  }, 500)
}

function handleCancel() {
  if (isProcessing.value) return
  emit('cancel')
}
</script>

