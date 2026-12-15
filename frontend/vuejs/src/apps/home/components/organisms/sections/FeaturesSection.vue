<!--
  Step 01 — Build, from the first project to a growing app (the Frame look,
  styles/frame.css).
  It opens on creating a project: one short summary and the create form in a
  painted frame. Then the workspace that keeps the app growing: its
  screenshot, three close-ups of the real app, and the three points in words.
-->
<template>
  <section class="fm-sec">
    <div class="sl-wrap">
      <div class="fm-head">
        <div>
          <p class="fm-step"><b>01</b><span>Build</span></p>
          <h2 class="sl-display sl-h2">Build your app</h2>
        </div>
        <p class="sl-lede">
          Describe your app in a few words and Imagi builds the first version. Then keep
          building by asking, with your own AI doing the work.
        </p>
      </div>

      <!-- First, creating the app: one short summary, then the create form -->
      <div class="fm-sub">
        <h3 class="create-summary__title">Start with a short brief</h3>
        <p class="sl-lede">
          Name your app and say what it is and how it should work, in your own words. Pick a
          look if you like, then choose Create app and the first version starts building.
        </p>
      </div>

      <ArtFrame
        tone="peach"
        narrow
        src="/product/create-brief.webp"
        alt="The Imagi create form for Ticker Insights: the app's name as the headline, its steps checked off on a lit rail, and a live preview of the app beside them with the Create app button."
        :width="2312"
        :height="1718"
      />

      <!-- Then the app keeps growing: the workspace, close-ups, then the three points -->
      <div class="fm-sub">
        <h3>Keep building by asking</h3>
        <p class="sl-lede">
          Ask for changes in plain words. A coordinator plans the work, threads build it side
          by side, and your app runs live beside the chat so you and Imagi can test it.
        </p>
      </div>

      <ArtFrame
        tone="lilac"
        narrow
        src="/product/build-workspace.webp"
        alt="The Imagi build workspace: the coordinator has split a request into two threads, one finished and one still working, and on the right the live stock-tracking app it wrote, with a watchlist snapshot of AAPL, TSLA and MSFT prices."
        :width="2400"
        :height="1500"
        caption="A real project mid-conversation: Ticker Insights, with one thread finished and one still working."
      />

      <!-- Close-ups for the three points: asking you, threads at work, testing in a browser -->
      <ArtFrame tone="sky" class="fm-after-figure">
        <div class="fm-float fm-float--3">
          <ProductPanel kind="ask" />
          <ProductPanel kind="threads" />
          <ProductPanel kind="browser" />
        </div>
      </ArtFrame>

      <ul class="fm-cols">
        <li v-for="feature in features" :key="feature.title">
          <h3 class="sl-card__title">{{ feature.title }}</h3>
          <p>{{ feature.description }}</p>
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
  name: 'FeaturesSection',
  components: { ArtFrame, ProductPanel },
  props: {
    features: {
      type: Array,
      default: () => [
        {
          title: 'You stay in charge',
          description: 'When something is yours to decide, the coordinator asks, and you answer in a tap.',
          icon: 'chat'
        },
        {
          title: 'Work keeps going',
          description: 'Threads keep building if you close the tab, and fix their own errors along the way.',
          icon: 'teams'
        },
        {
          title: 'Imagi tests like a person',
          description: 'It clicks and types through your app in its own browser to check its work.',
          icon: 'design'
        }
      ]
    }
  }
})
</script>
