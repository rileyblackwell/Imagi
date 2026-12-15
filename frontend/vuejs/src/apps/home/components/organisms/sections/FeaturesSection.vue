<!--
  Step 01 — Build, from the first project to a growing app.
  It opens on creating a project: one short summary and the create form
  on stage. Then the workspace that
  keeps the app growing: three cards and a screenshot of the real thing.
-->
<template>
  <section
    class="sl-sec isolate overflow-hidden
      before:pointer-events-none before:absolute before:left-1/2 before:top-0 before:z-[-1] before:h-[560px]
      before:w-[min(1100px,140vw)] before:-translate-x-1/2 before:content-['']
      before:bg-[radial-gradient(ellipse_50%_60%_at_50%_0%,var(--sl-section-glow),transparent_70%)]"
  >
    <!-- A softer pool of light at the top of each step -->
    <div class="sl-wrap">
      <div v-reveal class="sl-head">
        <p class="sl-eyebrow"><span class="sl-grad-text font-bold">01</span><span>Build</span></p>
        <h2 class="sl-display sl-h2">Build your app</h2>
        <p class="sl-lede">
          Describe your app in a few words and Imagi builds the first version. Then keep
          building by asking, with your own AI doing the work.
        </p>
      </div>

      <!-- First, creating the app: one short summary, then the create form -->
      <!-- mt is important: .sl-display zeroes the margin -->
      <div v-reveal="{ delay: 60 }" class="sl-head !mt-[clamp(48px,6vw,72px)]">
        <h3 class="create-summary__title sl-display sl-h2 !text-[length:clamp(28px,3.2vw,40px)]">Start with a short brief</h3>
        <p class="sl-lede">
          Name your app and say what it is and how it should work, in your own words. Pick a
          look if you like, then choose Create app and the first version starts building.
        </p>
      </div>

      <!-- The create form itself, filled in for Ticker Insights, held to 920px so the words lead -->
      <div v-reveal="{ delay: 120 }" class="sl-stage mx-auto max-w-[920px]">
        <ProductShot
          src="/product/create-brief.webp"
          alt="The Imagi create form for Ticker Insights: the app's name as the headline, its steps checked off on a lit rail, and a live preview of the app beside them with the Create app button."
          :width="2312"
          :height="1718"
          label="imagi — new project"
        />
      </div>

      <!-- Then the app keeps growing: three cards on the workspace, then its screenshot -->
      <!-- mt is important: .sl-display zeroes the margin -->
      <div v-reveal class="sl-head !mt-[clamp(80px,10vw,128px)]">
        <h3 class="sl-display sl-h2 !text-[length:clamp(28px,3.2vw,40px)]">Keep building by asking</h3>
        <p class="sl-lede">
          Ask for changes in plain words. A coordinator plans the work, threads build it side
          by side, and your app runs live beside the chat so you and Imagi can test it.
        </p>
      </div>

      <div class="sl-cards">
        <article
          v-for="(feature, index) in features"
          :key="feature.title"
          v-reveal="{ delay: 80 + index * 80 }"
          class="sl-card"
        >
          <span class="sl-card__icon"><LineIcon :name="feature.icon" /></span>
          <h3 class="sl-card__title">{{ feature.title }}</h3>
          <p class="sl-card__body">{{ feature.description }}</p>
          <ul class="sl-highlights">
            <li v-for="highlight in feature.highlights" :key="highlight">{{ highlight }}</li>
          </ul>
        </article>
      </div>

      <!-- The workspace itself, illustrating the three cards above it -->
      <!-- Held narrower than the text measure, so the words lead -->
      <div v-reveal="{ delay: 120 }" class="sl-stage mx-auto max-w-[920px]">
        <ProductShot
          src="/product/build-workspace.webp"
          alt="The Imagi build workspace: the coordinator has split a request into two threads, one finished and one still working, and on the right the live stock-tracking app it wrote, with a watchlist snapshot of AAPL, TSLA and MSFT prices."
          :width="2400"
          :height="1500"
          label="imagi — build workspace"
          caption="A real project mid-conversation: Ticker Insights, with one thread finished and one still working."
        />
      </div>
    </div>
  </section>
</template>

<script>
import { defineComponent } from 'vue'
import reveal from '@/apps/home/directives/reveal'
import { ProductShot } from '@/apps/home/components/atoms'
import { LineIcon } from '@/shared/components'

export default defineComponent({
  name: 'FeaturesSection',
  components: { LineIcon, ProductShot },
  directives: { reveal },
  props: {
    features: {
      type: Array,
      default: () => [
        {
          title: 'Just say what you want',
          description: 'Ask for a page, a feature or a fix in plain words. The coordinator turns it into a plan and checks with you when something is yours to decide.',
          icon: 'chat',
          highlights: ['Plain-language requests', 'Questions you answer in a tap', 'Real React and Django code']
        },
        {
          title: 'Threads do the work',
          description: 'The coordinator hands the work to threads that build side by side. They keep going if you close the tab, and fixes go back to the thread that caused them.',
          icon: 'teams',
          highlights: ['Pages built in parallel', 'Fixes its own errors', 'Keeps working while you’re away']
        },
        {
          title: 'A live app beside you',
          description: 'Your app runs next to the chat the whole time. The agent uses it like a person would, clicking and typing to check its own work, and so can you.',
          icon: 'design',
          highlights: ['Live preview', 'The agent drives your app', 'Changes land as they’re made']
        }
      ]
    }
  }
})
</script>
