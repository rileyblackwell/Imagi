<!-- The top bar's frame: one slab of liquid glass with the wordmark and three
     slots. Its look lives in shared/styles/nav-glass.css and the bending edge
     in shared/utils/liquidGlass.ts. -->
<template>
  <!-- top-0 left-0 right-0 is load-bearing, not decoration. A fixed box with
       `top: auto` is painted at its *static* position — where it would have sat
       in normal flow — so without the anchor the bar's placement is a function
       of whatever else happens to be in flow above it. That is fine on a hard
       load and wrong during a route change: App.vue crossfades the two pages,
       so for one layout pass the outgoing page is still in flow above the
       incoming one, and the bar resolves to the bottom of the page you just
       left. It stayed there until the next reload. -->
  <nav
    aria-label="Primary"
    class="nav-slab crisp-text fixed top-0 left-0 right-0 z-50 w-full overflow-visible font-body"
    :class="{ 'nav-slab--flush': flush, 'nav-slab--thin': isThin, 'nav-slab--open': menuHeight > 0 }"
    :style="{ '--nav-menu-h': `${menuHeight}px` }"
  >
    <!-- The glass is a sibling of the bar's content, not its parent: a menu
         inside a blurred box can't blur the page behind it. -->
    <span ref="glass" class="nav-slab__glass" aria-hidden="true"><span class="nav-slab__lip"></span></span>
    <span v-show="menuHeight === 0" ref="glow" class="nav-slab__glow" aria-hidden="true"></span>

    <div class="relative h-full px-6 sm:px-8 lg:px-12" :class="fluid ? 'w-full' : 'max-w-7xl mx-auto'">
      <!-- The bar is fixed, so in an app shell everything below it is pushed
           down by the `nav` spacing token (tailwind.config.js): the flush
           slab's height plus its hairline. Change one and change the other. -->
      <div
        class="relative flex items-center h-full"
        @pointerover="onPoint"
        @focusin="onPoint"
        @pointerleave="lightCurrent"
        @focusout="lightCurrent"
      >
        <!-- Left section -->
        <div class="flex items-center z-10">
          <!-- Leading slot sits before the wordmark (e.g. the sidebar toggle) -->
          <slot name="left-leading"></slot>
          <ImagiLogo size="md" />
          <slot name="left"></slot>
        </div>

        <!-- Center section -->
        <div class="absolute inset-0 flex items-center justify-center pointer-events-none">
          <div class="pointer-events-auto">
            <slot name="center"></slot>
          </div>
        </div>

        <!-- Right section -->
        <div class="relative ml-auto flex items-center h-full justify-end z-10">
          <slot name="right"></slot>
        </div>
      </div>
    </div>

    <!-- A menu the slab grows down to hold (the phone menu) -->
    <div ref="menu" class="absolute top-full inset-x-0">
      <slot name="menu"></slot>
    </div>
  </nav>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, onUpdated } from 'vue'
import { ImagiLogo } from '@/shared/components/molecules'
import { attachLiquidGlass } from '@/shared/utils/liquidGlass'

const props = defineProps({
  /**
   * When true, the navbar spans the full viewport width with edge padding,
   * keeping the logo and actions in the true corners at every screen size.
   * When false (default), content is capped at max-w-7xl and centered.
   */
  fluid: {
    type: Boolean,
    default: false
  },
  /**
   * For app shells, whose panels sit right against the bar: square corners and
   * one fixed height. Otherwise the slab is rounded and thins on scroll.
   */
  flush: {
    type: Boolean,
    default: false
  }
})

const glass = ref<HTMLElement>()
const glow = ref<HTMLElement>()
const menu = ref<HTMLElement>()
const menuHeight = ref(0)

// Thin on the way down, full again near the top or on the way back up
const isThin = ref(false)
let lastY = 0
const updateScroll = () => {
  const y = window.scrollY
  const moved = y - lastY
  lastY = y
  if (y < 60) isThin.value = false
  else if (moved > 2) isThin.value = true
  else if (moved < -6) isThin.value = false
}

// The light on the lower edge sits under the link being pointed at, or else
// under the current page's link.
let isLit = false
let litAt = 0
const light = (link: HTMLElement | null | undefined, slide = true) => {
  const el = glow.value
  if (!el?.parentElement) return
  if (!link?.offsetWidth) {
    el.style.opacity = '0'
    isLit = false
    return
  }
  const bar = el.parentElement.getBoundingClientRect()
  const box = link.getBoundingClientRect()
  const left = box.left - bar.left - 14
  const goingRight = left > litAt
  const move = slide && isLit
  el.style.setProperty('--glow-left', !move ? '0s' : goingRight ? '0.46s' : '0.28s')
  el.style.setProperty('--glow-right', !move ? '0s' : goingRight ? '0.28s' : '0.46s')
  el.style.left = `${left}px`
  el.style.right = `${bar.right - box.right - 14}px`
  el.style.opacity = '1'
  litAt = left
  isLit = true
}

const currentLink = () =>
  Array.from(glow.value?.parentElement?.querySelectorAll<HTMLElement>('.site-nav-link.is-active') ?? [])
    .find((link) => link.offsetWidth)
const lightCurrent = () => light(currentLink())
const onPoint = (event: Event) => {
  const link = (event.target as HTMLElement).closest<HTMLElement>('.site-nav-link')
  if (link) light(link)
}

let detachGlass = () => {}
let observer: ResizeObserver | undefined

onMounted(() => {
  lastY = window.scrollY
  window.addEventListener('scroll', updateScroll, { passive: true })
  light(currentLink(), false)
  if (glass.value) {
    detachGlass = attachLiquidGlass(
      glass.value,
      props.flush ? { radius: 0, rim: 20, pull: 24, split: 0.13 } : { radius: 30, rim: 28, pull: 40, split: 0.13 }
    )
  }
  if (typeof ResizeObserver === 'undefined') return
  // Follows the menu opening and closing, and links that move when the window
  // or the typeface changes
  observer = new ResizeObserver((entries) => {
    menuHeight.value = menu.value?.offsetHeight ?? 0
    if (entries.some((entry) => entry.target !== menu.value)) light(currentLink(), false)
  })
  if (menu.value) observer.observe(menu.value)
  const center = menu.value?.parentElement?.querySelector('.justify-center')
  if (center) {
    observer.observe(center)
    if (center.firstElementChild) observer.observe(center.firstElementChild)
  }
})

// The slots re-render inside this component, so a new current page lands here
let lastCurrent: HTMLElement | undefined
onUpdated(() => {
  const link = currentLink()
  if (link === lastCurrent) return
  lastCurrent = link
  light(link)
})

onUnmounted(() => {
  window.removeEventListener('scroll', updateScroll)
  observer?.disconnect()
  detachGlass()
})
</script>
