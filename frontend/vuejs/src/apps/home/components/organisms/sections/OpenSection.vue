<!--
  Why build with Imagi, straight after the hero: what Imagi is in one line,
  then three reasons to use it as Spotlight cards.
-->
<template>
  <section
    class="sl-sec scroll-mt-14 isolate overflow-hidden
      before:pointer-events-none before:absolute before:left-1/2 before:top-0 before:z-[-1] before:h-[560px]
      before:w-[min(1100px,140vw)] before:-translate-x-1/2 before:content-['']
      before:bg-[radial-gradient(ellipse_50%_60%_at_50%_0%,var(--sl-section-glow),transparent_70%)]"
  >
    <div class="sl-wrap">
      <div v-reveal class="sl-head">
        <h2 class="sl-display sl-h2">Why build with Imagi</h2>
        <p class="sl-lede">
          Imagi is an open-source app builder for everyone, whether you code or not. Describe
          anything from a simple site to a full web app, and Imagi helps you build it with the AI
          you already use.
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
          <h3 class="sl-card__title">{{ card.title }}</h3>
          <p class="sl-card__body">{{ card.description }}</p>
        </article>
      </div>
    </div>
  </section>
</template>

<script>
import { defineComponent } from 'vue'
import reveal from '@/apps/home/directives/reveal'
import { LineIcon } from '@/shared/components'

export default defineComponent({
  name: 'OpenSection',
  components: { LineIcon },
  directives: { reveal },
  props: {
    cards: {
      type: Array,
      default: () => [
        {
          title: 'Bring your own AI',
          description: 'Connect the AI subscription you already pay for, so there’s no extra AI bill.',
          icon: 'chat'
        },
        {
          title: 'Launch when you’re ready',
          description: 'One click puts your app online with its own link.',
          icon: 'launch'
        },
        {
          title: 'Open and transparent',
          description:
            'Imagi is open source, so nothing’s hidden, you’re never locked in, and you’re free to change Imagi itself to make it your own.',
          icon: 'teams'
        }
      ]
    }
  }
})
</script>
