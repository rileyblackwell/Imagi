<!-- The theme switch: System, Light and Dark (.switch, shared/styles/buttons.css). -->
<template>
  <div class="switch" role="group" :aria-label="label">
    <button
      v-for="option in options"
      :id="`${idPrefix}-${option.value}`"
      :key="option.value"
      type="button"
      :aria-pressed="currentTheme === option.value ? 'true' : 'false'"
      :title="option.value === 'system' ? `Follow your device (${effectiveTheme} now)` : undefined"
      @click="selectTheme(option.value)"
    >
      {{ option.label }}
    </button>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useThemeStore } from '@/shared/stores/theme'

type Theme = 'light' | 'dark' | 'system'

withDefaults(
  defineProps<{
    /** Each button's id is `<idPrefix>-<theme>`; a second switch on the page
     *  (Settings > Appearance, beside the footer's) needs its own prefix. */
    idPrefix?: string
    /** The group's accessible name. */
    label?: string
  }>(),
  { idPrefix: 'theme-toggle', label: 'Theme' }
)

const themeStore = useThemeStore()

const currentTheme = computed(() => themeStore.currentTheme)
const effectiveTheme = computed(() => themeStore.effectiveTheme)

const options: { value: Theme; label: string }[] = [
  { value: 'system', label: 'System' },
  { value: 'light', label: 'Light' },
  { value: 'dark', label: 'Dark' },
]

const selectTheme = (theme: Theme) => {
  themeStore.setTheme(theme)
}
</script>
