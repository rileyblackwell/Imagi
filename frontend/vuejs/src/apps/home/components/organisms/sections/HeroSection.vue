<!--
  Hero — prompt first, under the spotlight.

  The call to action is the product's own first step: a box to describe the
  app or site, lit from above like a command bar on a stage. While the visitor
  hasn't touched it, the placeholder types out an example. As soon as the
  visitor focuses or types, the demo stops and stays out of the way.

  Below it, the build workspace in a large painted frame (the Frame look,
  styles/frame.css), so the first screen shows what Imagi looks like.
-->
<template>
  <section class="sl-opener">
    <div class="sl-wrap sl-opener__inner">
      <!-- mt is important: .sl-display zeroes the margin -->
      <h1 class="hero-item sl-display sl-h1 max-w-[13ch] text-balance !mt-[6px]" style="animation-delay: 60ms">
        The open source way to build and deploy apps
      </h1>

      <p class="hero-item sl-lede hero-lede" style="animation-delay: 120ms">
        Describe a website or web app and build it with Imagi. Connect your own AI accounts to
        power it, then deploy your app when it&rsquo;s ready.
      </p>

      <div class="hero-item mt-[18px] w-full max-w-[760px] text-left" style="animation-delay: 180ms">
        <IdeaPrompt
          input-id="hero-idea"
          :placeholder="placeholder"
          :suggestions="suggestions"
          restore
          @engage="stopDemo"
        />
      </div>

      <div
        class="hero-item mt-[6px] flex flex-wrap items-center justify-center gap-x-[22px] gap-y-[10px] text-[15px]
          text-sl-muted max-[560px]:flex-col max-[560px]:gap-3"
        style="animation-delay: 240ms"
      >
        <span>Build free with your own AI subscription. Pay only when you&rsquo;re ready to go live.</span>
      </div>

      <div class="hero-item fm-show w-full text-left" style="animation-delay: 300ms">
        <ArtFrame
          tone="dawn"
          src="/product/build-workspace.webp"
          alt="The Imagi build workspace: the coordinator has split a request into two threads, one finished and one still working, and on the right the live stock-tracking app it wrote, with a watchlist snapshot of AAPL, TSLA and MSFT prices."
          :width="2400"
          :height="1500"
          eager
        />
      </div>
    </div>
  </section>
</template>

<script>
import { defineComponent, ref, computed, onMounted, onBeforeUnmount } from 'vue'
import IdeaPrompt from '@/apps/home/components/molecules/IdeaPrompt.vue'
import ArtFrame from '@/apps/home/components/atoms/media/ArtFrame.vue'

// Ideas the placeholder types out while the box is untouched: a side project,
// a small business site and a personal site, so it's clear Imagi builds more
// than one kind.
export const EXAMPLES = [
  'A stock tracker for everyday investors, with a watchlist and AI-written weekly summaries',
  'A one-page site for my dog-grooming studio, with prices, photos and a booking form',
  'A personal website with my resume, a few of my projects and a way to get in touch'
]

// The starting choices under the prompt. The home page's closing section
// offers the same ones, so the page ends the way it began.
export const SUGGESTIONS = [
  { label: 'Website', text: 'A simple website for my ' },
  { label: 'Web app', text: 'A web app that helps ' },
  { label: 'Mobile app', text: 'A mobile app for ' }
]

const IDLE_PLACEHOLDER = 'Describe what you want to build…'
const TYPE_MS = 32
const HOLD_MS = 5200

export default defineComponent({
  name: 'HeroSection',
  components: { IdeaPrompt, ArtFrame },
  setup() {
    const typed = ref(EXAMPLES[0])
    const demoOn = ref(false)
    let timers = []

    // While the demo runs, the placeholder is the example being typed. Once the
    // visitor engages, it goes back to a plain instruction.
    const placeholder = computed(() => (demoOn.value ? typed.value : IDLE_PLACEHOLDER))

    const suggestions = SUGGESTIONS

    const later = (fn, ms) => timers.push(setTimeout(fn, ms))
    const clearTimers = () => {
      timers.forEach(clearTimeout)
      timers = []
    }

    const play = (i) => {
      if (!demoOn.value) return
      const full = EXAMPLES[i]
      let n = 0
      const tick = () => {
        if (!demoOn.value) return
        n += 1
        typed.value = full.slice(0, n)
        if (n < full.length) {
          later(tick, TYPE_MS)
          return
        }
        // Hold the finished example, then type the next one.
        later(() => play((i + 1) % EXAMPLES.length), HOLD_MS)
      }
      typed.value = full.slice(0, 1)
      n = 1
      later(tick, TYPE_MS)
    }

    const stopDemo = () => {
      demoOn.value = false
      clearTimers()
    }

    onMounted(() => {
      // Reduced motion: no typing, no cycling — the first example sits still.
      const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
      if (reduce) return
      demoOn.value = true
      later(() => play(0), 900)
    })

    onBeforeUnmount(clearTimers)

    return { placeholder, suggestions, stopDemo }
  }
})
</script>

<style scoped>
/* Staggered entrance on load. Stays CSS: a scoped @keyframes name is hashed,
   so a utility can't reference it. */
.hero-item {
  animation: hero-rise 0.85s var(--app-ease) both;
}

@keyframes hero-rise {
  from {
    opacity: 0;
    transform: translateY(18px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .hero-item {
    animation: none;
  }
}
</style>
