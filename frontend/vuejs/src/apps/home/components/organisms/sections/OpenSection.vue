<!--
  Why Imagi — what sets it apart, straight after "What Imagi is".
  Three Spotlight cards: open source (true today), bring your own AI
  accounts and simple deploys (both being built, and labelled that way so
  the page never promises what isn't live yet).
-->
<template>
  <section
    id="why-imagi"
    class="sl-sec scroll-mt-14 isolate overflow-hidden
      before:pointer-events-none before:absolute before:left-1/2 before:top-0 before:z-[-1] before:h-[560px]
      before:w-[min(1100px,140vw)] before:-translate-x-1/2 before:content-['']
      before:bg-[radial-gradient(ellipse_50%_60%_at_50%_0%,var(--sl-section-glow),transparent_70%)]"
  >
    <div class="sl-wrap">
      <div v-reveal class="sl-head">
        <p class="sl-eyebrow">Why Imagi</p>
        <h2 class="sl-display sl-h2">Open, simple and yours</h2>
        <p class="sl-lede">
          Most AI app builders are closed and charge for AI at API prices, which runs out
          fast. Imagi is built the other way around.
        </p>
      </div>

      <div class="sl-cards">
        <article
          v-for="(card, index) in cards"
          :key="card.title"
          v-reveal="{ delay: 80 + index * 80 }"
          class="sl-card"
        >
          <span class="sl-card__icon"><LineIcon :name="card.icon" /></span>
          <h3 class="sl-card__title">
            <span>{{ card.title }}</span>
            <StatusBadge v-if="card.soon" class="ml-2 align-middle" tone="neutral" label="Coming soon" />
          </h3>
          <p class="sl-card__body">{{ card.description }}</p>
          <ul class="sl-highlights">
            <li v-for="highlight in card.highlights" :key="highlight">{{ highlight }}</li>
          </ul>
        </article>
      </div>
    </div>
  </section>
</template>

<script>
import { defineComponent } from 'vue'
import reveal from '@/apps/home/directives/reveal'
import { LineIcon, StatusBadge } from '@/shared/components'

export default defineComponent({
  name: 'OpenSection',
  components: { LineIcon, StatusBadge },
  directives: { reveal },
  props: {
    cards: {
      type: Array,
      default: () => [
        {
          title: 'Open source',
          description: 'Imagi’s code is public under the MIT license. See how it works, run it yourself, or help build what comes next.',
          icon: 'teams',
          highlights: ['MIT licensed', 'Code on GitHub', 'Real React and Django underneath'],
          soon: false
        },
        {
          title: 'Your own AI accounts',
          description: 'Connect the AI subscriptions you already pay for and build with them, instead of paying again at API prices.',
          icon: 'chat',
          highlights: ['ChatGPT, Gemini and more', 'Use the plan you already have', 'No metered AI bill from us'],
          soon: true
        },
        {
          title: 'Simple, cheap deploys',
          description: 'Put your site or app online in a few steps, hosted on Railway. Building stays free; you only pay to deploy.',
          icon: 'launch',
          highlights: ['Hosted on Railway', 'Free to build', 'Simple plans to go live'],
          soon: true
        }
      ]
    }
  }
})
</script>
