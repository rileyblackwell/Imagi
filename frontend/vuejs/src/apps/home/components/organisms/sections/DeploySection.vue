<!--
  Step 03 — Deploy, which is still being built.
  It takes the place step 03 Run used to have on Home. It says plainly that
  deploying isn't available yet, then names what is planned on the homepage's
  step row, so it reads as the direction rather than a live feature. No
  prices: the deploy plans aren't final.
-->
<template>
  <section
    id="deploy"
    class="sl-sec scroll-mt-14 isolate overflow-hidden
      before:pointer-events-none before:absolute before:left-1/2 before:top-0 before:z-[-1] before:h-[560px]
      before:w-[min(1100px,140vw)] before:-translate-x-1/2 before:content-['']
      before:bg-[radial-gradient(ellipse_50%_60%_at_50%_0%,var(--sl-section-glow),transparent_70%)]"
  >
    <div class="sl-wrap">
      <div v-reveal class="sl-head">
        <p class="sl-eyebrow">
          <span class="sl-grad-text font-bold">03</span><span>Deploy</span><StatusBadge tone="neutral" label="Coming soon" />
        </p>
        <h2 class="sl-display sl-h2">Put it online, simply</h2>
        <p class="sl-lede">
          Deploying from Imagi is being built now. When it&rsquo;s ready, going live will take
          a few steps and cost less than you&rsquo;d expect.
        </p>
      </div>

      <ol
        v-reveal="{ delay: 60 }"
        class="mx-0 mb-0 mt-[clamp(48px,6vw,72px)] grid list-none grid-cols-3 gap-0 border-t border-t-sl-line p-0
          max-[560px]:grid-cols-1 max-[560px]:gap-y-5"
      >
        <li
          v-for="(item, index) in plans"
          :key="item.title"
          class="flex min-w-0 flex-col gap-2 pb-0 pr-[clamp(16px,2vw,28px)] pt-6 max-[560px]:pr-0"
          :class="index > 0
            ? 'border-l border-l-sl-line pl-[clamp(16px,2vw,28px)] max-[560px]:pl-0 max-[560px]:[border-left:0] max-[560px]:border-t max-[560px]:border-t-sl-line max-[560px]:pt-5'
            : 'pl-0'"
        >
          <span class="text-[12px] font-semibold uppercase tracking-[0.18em] text-sl-muted">{{ item.when }}</span>
          <h3 class="deploy-step__title m-0 text-[18px] font-semibold tracking-[-0.01em]">{{ item.title }}</h3>
          <p class="m-0 text-[15px] text-sl-muted text-pretty">{{ item.body }}</p>
        </li>
      </ol>
    </div>
  </section>
</template>

<script>
import { defineComponent } from 'vue'
import reveal from '@/apps/home/directives/reveal'
import { StatusBadge } from '@/shared/components'

export default defineComponent({
  name: 'DeploySection',
  components: { StatusBadge },
  directives: { reveal },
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
