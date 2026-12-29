<!--
  Step 02 — Deploy: one click puts your app online, and a monthly plan keeps
  it running (the Frame look, shared/styles/frame.css). A painted frame shows the
  app and its database online and what costs what; the three points
  underneath name where it's hosted, how it's paid for, and importing a
  project later. Prices live on the pricing page. It is laid out like Build:
  a centred head, a painted frame, then three columns.
-->
<template>
  <section id="deploy" class="fm-sec scroll-mt-14">
    <div class="sl-wrap">
      <div class="fm-mid">
        <p class="fm-step"><b>02</b><span>Deploy</span></p>
        <h2 class="sl-display sl-h2">Put it online, simply</h2>
        <p class="sl-lede">
          When your app is ready, one click puts it online with its own link. Building is free,
          and a monthly plan keeps your apps running.
        </p>
      </div>

      <ArtFrame tone="dawn">
        <div class="fm-float">
          <ProductPanel kind="services" />
          <ProductPanel kind="costs" />
        </div>
      </ArtFrame>

      <ul class="fm-cols">
        <li v-for="item in plans" :key="item.title">
          <span class="fm-label">{{ item.when }}</span>
          <h3 class="deploy-step__title">{{ item.title }}</h3>
          <p>{{ item.body }}</p>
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
  name: 'DeploySection',
  components: { ArtFrame, ProductPanel },
  props: {
    plans: {
      type: Array,
      default: () => [
        { when: 'Hosting', title: 'Runs on Railway', body: 'Your site or app goes live on Railway, with the servers and database set up for you.' },
        { when: 'Pricing', title: 'Free to build, pay to deploy', body: 'Building and connecting your AI accounts cost nothing. You only pay once your app is online.' },
        { when: 'Later', title: 'Bring a project in', body: 'Started an app with another tool? Import it and keep building it here.' }
      ]
    }
  }
})
</script>
