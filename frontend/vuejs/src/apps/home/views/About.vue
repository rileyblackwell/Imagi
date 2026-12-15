<!--
  About page — on the home page's Spotlight stage.

  Deeper than the homepage, lighter than the docs. It tells the homepage's
  story in the same order and words (why Imagi, 01 Build, 02 Deploy), then
  what it costs. It borrows the homepage's shapes: centred section heads, the
  step row on a hairline, one workspace shot on stage, and the fact row.
  Light and dark come from shared/styles/spotlight.css.
-->
<template>
  <div class="spotlight about-page">
    <DefaultLayout>
      <!-- Opening statement -->
      <section class="sl-opener">
        <div class="sl-spot" aria-hidden="true"></div>
        <div class="sl-dots" aria-hidden="true"></div>

        <div class="sl-wrap sl-opener__inner">
          <p class="about-rise sl-eyebrow sl-pill">
            <span class="sl-pip" aria-hidden="true"></span>
            <span>About Imagi</span>
          </p>
          <!-- mt is important: .sl-display zeroes the margin -->
          <h1 class="about-rise sl-display sl-h1 max-w-[13ch] !mt-[6px]" style="animation-delay: 60ms">
            An idea is <em class="sl-run">enough</em>
          </h1>
          <p class="about-rise sl-lede" style="animation-delay: 120ms">
            Imagi is an open-source app builder for everyone, whether you code or not. You build
            your app with the AI you already use, then put it online when it&rsquo;s ready. Here
            is how it works.
          </p>
        </div>
      </section>

      <!-- Why Imagi exists -->
      <section class="sl-sec" :class="stepSection">
        <div class="sl-wrap">
          <div v-reveal class="sl-head">
            <p class="sl-eyebrow">Why Imagi</p>
            <h2 class="sl-display sl-h2">App builders should be open and affordable</h2>
            <p class="sl-lede">
              AI app builders have shown that anyone can make software by describing it. Most
              are closed, and charging for AI at API prices means your usage runs out fast.
              Imagi is open source, and you build with the AI subscription you already pay for.
            </p>
          </div>

          <ul v-reveal="{ delay: 60 }" :class="[row, 'grid-cols-4 max-[900px]:gap-y-6']">
            <li v-for="(item, i) in principles" :key="item.title" :class="rowItem(i, 4)">
              <h3 :class="rowTitle">{{ item.title }}</h3>
              <p :class="rowBody">{{ item.body }}</p>
            </li>
          </ul>
        </div>
      </section>

      <div class="sl-divider" aria-hidden="true"></div>

      <!-- 01 Build: a short brief, then keep building by asking -->
      <section class="sl-sec" :class="stepSection">
        <div class="sl-wrap">
          <div v-reveal class="sl-head">
            <p class="sl-eyebrow"><span class="sl-grad-text font-bold">01</span><span>Build</span></p>
            <h2 class="sl-display sl-h2">Build your app</h2>
            <p class="sl-lede">
              Describe your app in a few words and Imagi builds the first version. Then keep
              building by asking, with your own AI doing the work.
            </p>
          </div>

          <!-- mt is important: .sl-display zeroes the margin -->
          <div v-reveal="{ delay: 60 }" class="sl-head !mt-[clamp(48px,6vw,72px)]">
            <h3 class="sl-display sl-h2 !text-[length:clamp(28px,3.2vw,40px)]">Start with a short brief</h3>
            <p class="sl-lede">
              Name your app and say what it is and how it should work, in your own words. Pick a
              look if you like, then choose Create app and the first version starts building.
            </p>
          </div>

          <ol v-reveal="{ delay: 60 }" :class="[row, 'grid-cols-4 max-[900px]:gap-y-6']">
            <li v-for="(item, i) in firstBuild" :key="item.title" :class="rowItem(i, 4)">
              <span :class="label">{{ item.when }}</span>
              <h3 :class="rowTitle">{{ item.title }}</h3>
              <p :class="rowBody">{{ item.body }}</p>
            </li>
          </ol>

          <!-- mt is important: .sl-display zeroes the margin -->
          <div v-reveal class="sl-head !mt-[clamp(80px,10vw,128px)]">
            <h3 class="sl-display sl-h2 !text-[length:clamp(28px,3.2vw,40px)]">Keep building by asking</h3>
            <p class="sl-lede">
              Ask for changes in plain words. A coordinator plans the work, threads build it side
              by side, and your app runs live beside the chat so you and Imagi can test it.
            </p>
          </div>

          <ul v-reveal="{ delay: 60 }" :class="[row, 'grid-cols-3 gap-y-0']">
            <li v-for="(item, i) in workspace" :key="item.title" :class="rowItem(i, 3)">
              <h3 :class="rowTitle">{{ item.title }}</h3>
              <p :class="rowBody">{{ item.body }}</p>
            </li>
          </ul>

          <!-- One workspace shot, held narrower than the text, as on Home -->
          <div v-reveal="{ delay: 120 }" class="sl-stage mx-auto max-w-[920px]">
            <ProductShot
              src="/product/build-workspace.webp"
              alt="The Imagi build workspace: the coordinator has split a request into two threads, one finished and one still working, and on the right the live stock-tracking app it wrote."
              :width="2400"
              :height="1500"
              label="imagi — build workspace"
            />
          </div>
        </div>
      </section>

      <div class="sl-divider" aria-hidden="true"></div>

      <!-- 02 Deploy -->
      <section class="sl-sec" :class="stepSection">
        <div class="sl-wrap">
          <div v-reveal class="sl-head">
            <p class="sl-eyebrow"><span class="sl-grad-text font-bold">02</span><span>Deploy</span></p>
            <h2 class="sl-display sl-h2">Put it online, simply</h2>
            <p class="sl-lede">
              When your app is ready, one click puts it online with its own link. Building is free,
              and a monthly plan keeps your apps running.
            </p>
          </div>

          <ul v-reveal="{ delay: 60 }" :class="[row, 'grid-cols-4 max-[900px]:gap-y-6']">
            <li v-for="(item, i) in deploy" :key="item.title" :class="rowItem(i, 4)">
              <span :class="label">{{ item.when }}</span>
              <h3 :class="rowTitle">{{ item.title }}</h3>
              <p :class="rowBody">{{ item.body }}</p>
            </li>
          </ul>
        </div>
      </section>

      <div class="sl-divider" aria-hidden="true"></div>

      <!-- What it costs -->
      <section class="sl-sec" :class="stepSection">
        <div class="sl-wrap">
          <div v-reveal class="sl-head">
            <p class="sl-eyebrow">Good to know</p>
            <h2 class="sl-display sl-h2">What it costs</h2>
            <p class="sl-lede">
              Building on Imagi is free. You build with the AI subscription you already pay for,
              so there&rsquo;s no extra AI bill. A monthly plan, from $10, keeps your apps online.
            </p>
          </div>

          <!-- The homepage's fact row: three centred cells between two hairlines -->
          <dl
            v-reveal="{ delay: 60 }"
            class="mx-0 mb-0 mt-[clamp(48px,6vw,72px)] grid grid-cols-3 border-y border-y-sl-line max-[900px]:grid-cols-1"
          >
            <div
              v-for="(fact, i) in facts"
              :key="fact.label"
              class="flex min-w-0 flex-col items-center gap-3 px-[clamp(16px,2.4vw,32px)] py-[clamp(32px,4vw,44px)] text-center"
              :class="{
                'border-l border-l-sl-line max-[900px]:border-t max-[900px]:border-t-sl-line max-[900px]:[border-left:0]':
                  i > 0
              }"
            >
              <dt :class="label">{{ fact.label }}</dt>
              <!-- m and font-weight are important: .sl-display and .sl-grad-text set them -->
              <dd
                class="sl-display sl-grad-text !m-0 text-[length:clamp(44px,5.2vw,72px)] !font-bold leading-none
                  tracking-[-0.045em] tabular-nums"
              >{{ fact.value }}</dd>
              <p class="m-0 max-w-[30ch] text-[15px] text-sl-muted text-pretty">{{ fact.caption }}</p>
            </div>
          </dl>
        </div>
      </section>

      <ClosingSection
        title="Try it on your idea"
        description="Start with a sentence about what you want to make. When you want every detail, the docs cover each step in full."
        primary-button-text="Start building"
        secondary-button-text="Read the docs"
        secondary-button-to="/docs"
      />
    </DefaultLayout>
  </div>
</template>

<script>
import { defineComponent } from 'vue'
import { DefaultLayout } from '@/shared/layouts'
import { ClosingSection } from '@/apps/home/components/organisms/sections'
import { ProductShot } from '@/apps/home/components/atoms'
import reveal from '@/apps/home/directives/reveal'

export default defineComponent({
  name: 'About',
  components: {
    DefaultLayout,
    ClosingSection,
    ProductShot
  },
  directives: { reveal },
  setup() {
    // The homepage's three reasons, plus who Imagi is for
    const principles = [
      { title: 'Bring your own AI', body: 'Connect the AI subscription you already pay for, so there’s no extra AI bill.' },
      { title: 'Launch when you’re ready', body: 'One click puts your app online with its own link.' },
      { title: 'Open and transparent', body: 'Imagi’s code is public under the MIT license, so nothing’s hidden and you’re never locked in.' },
      { title: 'For everyone', body: 'Whether you code or not. You ask in plain words, and every app is a real React and Django codebase.' }
    ]

    const firstBuild = [
      { when: 'Right away', title: 'The home page', body: 'Your app opens in the workspace with its home page on screen, and a fuller version replaces it moments later.' },
      { when: 'Side by side', title: 'The rest of the plan', body: 'Imagi works out the other pages your app needs and builds them at the same time.' },
      { when: 'Built in', title: 'Secure sign-in', body: 'Sign-in and register pages come ready and tested, then get restyled to match your home page.' },
      { when: 'Then', title: 'A first version', body: 'Pages appear in your app as they finish. From there you keep shaping it by asking.' }
    ]

    // The homepage's three workspace cards first, then three more details
    const workspace = [
      { title: 'You stay in charge', body: 'When something is yours to decide, the coordinator asks, and you answer in a tap.' },
      { title: 'Work keeps going', body: 'Threads keep building if you close the tab. Open one to follow or steer it.' },
      { title: 'Imagi tests like a person', body: 'It clicks and types through your app in its own browser to check its work.' },
      { title: 'A live preview', body: 'Your app runs beside the chat and changes as Imagi writes it.' },
      { title: 'Errors get fixed', body: 'If your app shows an error, it goes back to the thread that caused it, or to a new thread that fixes it.' },
      { title: 'Your choice of model', body: 'Pick which model does the work and how hard it thinks.' }
    ]

    // The homepage's Deploy row, plus mobile apps as a later step
    const deploy = [
      { when: 'Hosting', title: 'Runs on Railway', body: 'Your site or app goes live on Railway, with the servers and database set up for you.' },
      { when: 'Pricing', title: 'Free to build, pay to deploy', body: 'Building and connecting your AI accounts cost nothing. You only pay once your app is online.' },
      { when: 'Later', title: 'Bring a project in', body: 'Started an app with another tool? Import it and keep building it here.' },
      { when: 'Later', title: 'Mobile apps', body: 'Build mobile apps the same way you build sites and web apps.' }
    ]

    const facts = [
      { label: 'To build', value: 'Free', caption: 'No card needed, with as many projects as you need.' },
      { label: 'AI', value: 'Yours', caption: 'Connect the AI subscription you already pay for, like ChatGPT.' },
      { label: 'Source code', value: 'Open', caption: 'MIT licensed and public on GitHub.' }
    ]

    // A softer pool of light at the top of each section, as on Home's steps
    const stepSection = `isolate overflow-hidden
      before:pointer-events-none before:absolute before:left-1/2 before:top-0 before:z-[-1] before:h-[560px]
      before:w-[min(1100px,140vw)] before:-translate-x-1/2 before:content-['']
      before:bg-[radial-gradient(ellipse_50%_60%_at_50%_0%,var(--sl-section-glow),transparent_70%)]`

    // The homepage's step row: items on one hairline, divided by vertical
    // hairlines. Four or three across, two at 900px and below, one at 560px.
    const row = 'mx-0 mb-0 mt-[clamp(48px,6vw,72px)] grid list-none border-t border-t-sl-line p-0 max-[900px]:grid-cols-2 max-[560px]:grid-cols-1'
    const label = 'text-[12px] font-semibold uppercase tracking-[0.18em] text-sl-muted'
    const rowTitle = 'about-row__title m-0 text-[18px] font-semibold tracking-[-0.01em]'
    const rowBody = 'm-0 text-[15px] text-sl-muted text-pretty'

    // An item that starts a row drops its left hairline and padding. Every
    // wrapped row (at 3 cols, 2 cols <= 900px, or 1 col <= 560px) gets its
    // own top hairline so the grid rhythm stays consistent at every width.
    const rowItem = (i, across) => [
      'flex min-w-0 flex-col gap-2 px-[clamp(16px,2vw,28px)] pt-6 max-[560px]:pl-0 max-[560px]:pr-0 max-[560px]:[border-left:0]',
      across === 3 ? 'pb-7' : 'pb-6',
      (across === 3 ? i % 3 === 0 : i === 0) ? 'pl-0 [border-left:0]' : 'border-l border-l-sl-line',
      i % 2 === 0
        ? 'max-[900px]:pl-0 max-[900px]:[border-left:0]'
        : 'max-[900px]:pl-[clamp(16px,2vw,28px)] max-[900px]:[border-left:1px_solid_var(--sl-line)]',
      across === 3 && i >= 3 && 'border-t border-t-sl-line',
      across === 3 && i === 2 && 'max-[900px]:border-t max-[900px]:border-t-sl-line',
      across === 4 && i >= 2 && 'max-[900px]:border-t max-[900px]:border-t-sl-line',
      i === 1 && 'max-[560px]:border-t max-[560px]:border-t-sl-line'
    ]

    return { principles, firstBuild, workspace, deploy, facts, stepSection, row, label, rowTitle, rowBody, rowItem }
  }
})
</script>

<style scoped>
/* Staggered entrance on load, as on the home hero. Stays CSS: a scoped
   @keyframes name is hashed, so a utility can't reference it. */
.about-rise {
  animation: about-rise 0.85s var(--app-ease) both;
}

@keyframes about-rise {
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
  .about-rise {
    animation: none;
  }
}
</style>
