<!--
  Step 01 — Build, from the first project to a growing app (the Frame look,
  shared/styles/frame.css).
  It opens on creating a project: one short summary and the create form in a
  painted frame. Then the workspace that keeps the app growing: its
  screenshot and the three points in words. Deploy is laid out the same way:
  a centred head, a painted frame, then three columns.
-->
<template>
  <section class="fm-sec">
    <div class="sl-wrap">
      <div class="fm-mid">
        <p class="fm-step"><b>01</b><span>Build</span></p>
        <h2 class="sl-display sl-h2">Build your app</h2>
        <p class="sl-lede">
          Describe your app in a few words and Imagi builds the first version. Then keep
          building by asking, with your own AI doing the work.
        </p>
      </div>

      <!-- First, creating the app: one short summary, then the create form -->
      <div class="fm-mid fm-mid--sub">
        <h3 class="create-summary__title">Start with a short brief</h3>
        <p class="sl-lede">
          Name your app and say what it is and how it should work, in your own words. Pick a
          look if you like, then choose Create app and the first version starts building.
        </p>
      </div>

      <ArtFrame
        tone="peach"
        narrow
        src="/product/create-an-app.webp"
        alt="The Imagi Create an app page for Ticker Insights: the app's name as the headline, its first three steps checked off, and a live preview of the app beside them with the Create app button."
        :width="1160"
        :height="748"
      />

      <!-- Then the app keeps growing: the workspace, then the three points -->
      <div class="fm-mid fm-mid--sub">
        <h3>Keep building by asking</h3>
        <p class="sl-lede">
          Ask for changes in plain words. A coordinator plans the work, threads build it side
          by side, and your app runs live beside the chat so you and Imagi can test it.
        </p>
      </div>

      <ArtFrame
        tone="lilac"
        narrow
        src="/product/workspace-chat.webp"
        alt="The Imagi build workspace for Fade &amp; Co Barbershop: on the left a chat with your request and Imagi's replies as message bubbles, with each finished thread as a card, and on the right the live barbershop site it built, with its booking button."
        :width="1389"
        :height="868"
        caption="A real project: Fade &amp; Co Barbershop, a booking site built by a coordinator and its threads."
      />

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

export default defineComponent({
  name: 'FeaturesSection',
  components: { ArtFrame },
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
