<!--
  Why build with Imagi, straight after the hero: what Imagi is in one line,
  then the three reasons, shown first as pieces of the real app in a painted
  frame and then in words (the Frame look, shared/styles/frame.css).
-->
<template>
  <section class="fm-sec scroll-mt-14">
    <div class="sl-wrap">
      <div class="fm-head">
        <h2 class="sl-display sl-h2">Why build with Imagi</h2>
        <p class="sl-lede">
          Imagi is an open-source app builder for everyone, whether you code or not. Describe
          anything from a simple site to a full web app, and Imagi helps you build it with the AI
          you already use.
        </p>
      </div>

      <ArtFrame tone="sky">
        <div class="fm-float fm-float--3">
          <ProductPanel kind="ai" />
          <ProductPanel kind="deploy" />
          <ProductPanel kind="repo" />
        </div>
      </ArtFrame>

      <ul class="fm-cols">
        <li v-for="card in cards" :key="card.title">
          <h3 class="sl-card__title">{{ card.title }}</h3>
          <p>{{ card.description }}</p>
        </li>
      </ul>
    </div>
  </section>
</template>

<script>
import { defineComponent } from 'vue'
import ArtFrame from '@/apps/home/components/atoms/media/ArtFrame.vue'
import ProductPanel from '@/apps/home/components/molecules/ProductPanel.vue'

export default defineComponent({
  name: 'OpenSection',
  components: { ArtFrame, ProductPanel },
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
