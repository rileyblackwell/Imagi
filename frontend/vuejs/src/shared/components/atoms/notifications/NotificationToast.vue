<template>
  <TransitionGroup
    tag="div"
    enter-active-class="transition-all duration-500 ease-out"
    enter-from-class="transform translate-x-full opacity-0 scale-95"
    enter-to-class="transform translate-x-0 opacity-100 scale-100"
    leave-active-class="transition-all duration-300 ease-in"
    leave-from-class="transform translate-x-0 opacity-100 scale-100"
    leave-to-class="transform translate-x-full opacity-0 scale-95"
    class="fixed bottom-6 right-6 z-[100] flex flex-col-reverse space-y-3 space-y-reverse pointer-events-none"
  >
    <div
      v-for="notification in notifications"
      :key="notification.id"
      class="relative group overflow-hidden pointer-events-auto"
      @click="closeNotification(notification.id)"
    >
      <!-- A Frame panel, following the theme: the tone lives in the icon and
           the bar, never in the surface -->
      <div
        class="frame relative min-w-[320px] max-w-md overflow-hidden rounded-[18px] border border-sl-line bg-sl-surface shadow-sl-card cursor-pointer
               transition-transform duration-300 hover:-translate-y-0.5 motion-reduce:transition-none motion-reduce:hover:transform-none"
        :class="TONES[notification.type] ?? 'text-sl-muted'"
      >
        <div class="flex items-center gap-3 py-3.5 pl-4 pr-3">
          <i class="shrink-0 text-base" :class="getNotificationIcon(notification.type)" aria-hidden="true"></i>
          <p class="m-0 min-w-0 flex-1 text-[14px] font-medium leading-[1.5] text-sl-text">{{ notification.message }}</p>
          <button
            type="button"
            class="grid h-7 w-7 shrink-0 place-items-center rounded-full text-sl-muted transition-colors duration-200 hover:bg-sl-chip-bg hover:text-sl-text"
            aria-label="Close notification"
            @click.stop="closeNotification(notification.id)"
          >
            <i class="fas fa-times text-xs" aria-hidden="true"></i>
          </button>
        </div>

        <!-- How long it stays -->
        <div class="absolute inset-x-0 bottom-0 h-0.5">
          <div
            class="animate-progress-bar h-full bg-current"
            :style="{ animationDuration: `${notification.duration}ms` }"
          ></div>
        </div>
      </div>
    </div>
  </TransitionGroup>
</template>

<script setup>
import { computed } from 'vue';
import { useNotificationStore } from '@/shared/stores/notificationStore';

const store = useNotificationStore();
const notifications = computed(() => store.notifications);

/** The tone, as the text colour the icon and the bar take. */
const TONES = {
  success: 'text-sl-ok',
  error: 'text-sl-bad',
  delete: 'text-sl-bad',
  warning: 'text-sl-wait',
};

const getNotificationIcon = (type) => {
  switch (type) {
    case 'success':
      return 'fas fa-check-circle';
    case 'error':
      return 'fas fa-exclamation-circle';
    case 'delete':
      return 'fas fa-trash-alt';  // Trash icon for delete success
    case 'warning':
      return 'fas fa-exclamation-triangle';
    default:
      return 'fas fa-info-circle';
  }
};

const closeNotification = (id) => {
  store.removeNotification(id);
};
</script>

<style scoped>
/* The progress bar drains over each toast's duration (set inline). Stays CSS:
   a utility cannot name a scoped @keyframes. */
@keyframes progress-bar {
  from {
    width: 100%;
  }
  to {
    width: 0%;
  }
}

.animate-progress-bar {
  animation: progress-bar linear forwards;
}
</style>
