<!--
  SiteNavbarDropdown.vue — the navbar's "Product" menu.

  This used to carry a gradient-button system: two colour maps, a `gradientType`
  prop validating six values, and a `textStyle` flag. Its one caller passed
  `gradient-type="minimal" text-style`, which returned from the first branch of
  both computeds, so nothing below that line ever ran. What is left is what the
  component actually rendered.
-->
<template>
  <div class="relative" @mouseenter="openDropdown" @mouseleave="startCloseTimer">
    <!-- SiteNavbar's quiet link recipe, plus the open state -->
    <button
      type="button"
      class="site-nav-link group relative inline-flex items-center justify-center gap-1.5 py-2 px-3 rounded-full text-[0.875rem] whitespace-nowrap bg-transparent
             [transition:color_0.2s_cubic-bezier(0.22,1,0.36,1)]
             hover:text-sl-text aria-expanded:text-sl-text"
      :class="active ? 'is-active text-sl-text font-semibold' : 'text-[color:var(--glass-label)] font-medium'"
      aria-haspopup="true"
      :aria-expanded="isOpen ? 'true' : 'false'"
      @click="toggleDropdown"
    >
      <slot name="trigger">
        <span class="flex items-center gap-1.5 relative z-10">
          <slot></slot>
          <i
            class="fas fa-chevron-down nav-menu-chevron text-[9px] [transition:transform_0.2s_ease-in-out,opacity_0.2s_ease]"
            :class="isOpen ? 'is-open rotate-180 opacity-90' : 'opacity-[0.55]'"
            aria-hidden="true"
          ></i>
        </span>
      </slot>
    </button>

    <transition
      enter-active-class="transition-transform ease-[cubic-bezier(0.3,1.4,0.45,1)] duration-300 motion-reduce:transition-none"
      enter-from-class="scale-75 -translate-y-2"
      enter-to-class="scale-100 translate-y-0"
      leave-active-class="transition-transform ease-in duration-100 motion-reduce:transition-none"
      leave-from-class="scale-100 translate-y-0"
      leave-to-class="scale-75 -translate-y-2"
    >
      <div v-show="isOpen" class="absolute left-1/2 -translate-x-1/2 pt-3 w-max origin-top z-50">
        <!-- A smaller piece of the bar's glass (shared/styles/nav-glass.css).
             `.spotlight.site-frame` brings the Frame look's --sl-* tokens,
             since the navbar sits outside every page's .spotlight root. The
             panel never fades: a see-through parent switches its blur off. -->
        <div ref="panel" class="spotlight site-frame nav-menu nav-glass-panel relative min-w-[300px] p-[6px] overflow-hidden isolate">
          <slot name="menu"></slot>
        </div>
      </div>
    </transition>
  </div>
</template>

<script lang="ts">
import { defineComponent, computed, ref, onMounted, onUnmounted, type SlotsType } from 'vue'
import { attachLiquidGlass } from '@/shared/utils/liquidGlass'

export default defineComponent({
  name: 'SiteNavbarDropdown',
  props: {
    modelValue: {
      type: Boolean,
      default: false
    },
    // The current page is one of the menu's own (the projects pages), so the
    // trigger reads as the bar's current link
    active: {
      type: Boolean,
      default: false
    }
  },
  emits: ['update:modelValue'],
  slots: Object as SlotsType<{ default?: () => unknown; trigger?: () => unknown; menu?: () => unknown }>,
  setup(props, { emit }) {
    const isOpen = computed({
      get: () => props.modelValue,
      set: (value) => emit('update:modelValue', value)
    })

    let closeTimer: ReturnType<typeof setTimeout> | null = null

    const openDropdown = () => {
      if (closeTimer) {
        clearTimeout(closeTimer)
        closeTimer = null
      }
      isOpen.value = true
    }

    // A short grace period, so crossing the gap between the trigger and the
    // panel does not close the menu.
    const startCloseTimer = () => {
      closeTimer = setTimeout(() => {
        isOpen.value = false
      }, 150)
    }

    const toggleDropdown = () => {
      isOpen.value = !isOpen.value
    }

    const panel = ref<HTMLElement>()
    let detachGlass = () => {}
    onMounted(() => {
      if (panel.value) detachGlass = attachLiquidGlass(panel.value, { radius: 24, rim: 18, pull: 22 })
    })
    onUnmounted(() => {
      if (closeTimer) clearTimeout(closeTimer)
      detachGlass()
    })

    return {
      panel,
      isOpen,
      openDropdown,
      startCloseTimer,
      toggleDropdown
    }
  }
})
</script>
