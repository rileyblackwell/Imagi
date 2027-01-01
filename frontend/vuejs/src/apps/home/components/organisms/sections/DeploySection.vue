<!--
  Step 02 — Deploy: one click puts your app online, and a monthly plan keeps
  it running (the Frame look, shared/styles/frame.css). A painted frame shows the
  app online as a diagram, a frontend, a backend and Postgres; the three points
  underneath name where it's hosted, how it's paid for, and importing a
  project later. Prices live on the pricing page. It is laid out like Build:
  a centred head, a painted frame, then three large centred points.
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
        <DeployMap />
      </ArtFrame>

      <ul class="fm-points">
        <li v-for="item in plans" :key="item.title">
          <h3>{{ item.title }}</h3>
          <p>{{ item.body }}</p>
        </li>
      </ul>
    </div>
  </section>
</template>

<script>
import { defineComponent } from 'vue'
import ArtFrame from '@/apps/home/components/atoms/media/ArtFrame.vue'
import DeployMap from '@/apps/home/components/molecules/DeployMap.vue'

export default defineComponent({
  name: 'DeploySection',
  components: { ArtFrame, DeployMap },
  props: {
    plans: {
      type: Array,
      default: () => [
        { title: 'Runs on Railway', body: 'Your site or app goes live on Railway, with the servers and database set up for you.' },
        { title: 'Free to build, pay to deploy', body: 'Building and connecting your AI accounts cost nothing. You only pay once your app is online.' },
        { title: 'Bring a project in', body: 'Coming later. Import an app you started with another tool and keep building it here.' }
      ]
    }
  }
})
</script>
