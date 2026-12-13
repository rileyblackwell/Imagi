<!--
  What Imagi is — the short answer, straight after the hero.
  Who it is for in one line, then the three facts worth knowing before you
  start (free to build, open source, who it is made for) on one hairline
  row. Why it's different comes next, then the how in steps 01 to 03.
-->
<template>
  <section id="what-is-imagi" class="sl-sec scroll-mt-14">
    <div class="sl-wrap">
      <div v-reveal class="sl-head">
        <p class="sl-eyebrow">What Imagi is</p>
        <h2 class="sl-display sl-h2">For anyone with an idea</h2>
        <p class="sl-lede">
          Imagi builds websites and web apps from a description, whether you code or not.
          If you can explain it, you can make it.
        </p>
      </div>

      <!-- Three facts between two hairlines: two lit values and who it's for -->
      <dl
        v-reveal="{ delay: 60 }"
        class="mx-0 mb-0 mt-[clamp(48px,6vw,72px)] grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,1.3fr)]
          border-y border-y-sl-line max-[900px]:grid-cols-[minmax(0,1fr)]"
      >
        <div
          v-for="(fact, index) in facts"
          :key="fact.label"
          class="flex min-w-0 flex-col items-center gap-3 px-[clamp(16px,2.4vw,32px)] py-[clamp(32px,4vw,44px)] max-[900px]:py-7 text-center"
          :class="{
            'border-l border-l-sl-line max-[900px]:border-t max-[900px]:border-t-sl-line max-[900px]:[border-left:0]':
              index > 0
          }"
        >
          <dt class="fact__label text-[12px] font-semibold uppercase tracking-[0.18em] text-sl-muted">{{ fact.label }}</dt>
          <!-- m and font-weight are important: .sl-display and .sl-grad-text set them.
               The audience (last) is words, not a number, so it sits smaller on
               the same baseline. -->
          <dd
            class="fact__value sl-display flex min-h-[clamp(56px,6.4vw,84px)] items-end justify-center !m-0 !font-bold
              tabular-nums"
            :class="[
              { 'sl-grad-text': fact.lit },
              index === facts.length - 1
                ? 'text-[length:clamp(22px,2.2vw,28px)] leading-[1.2] tracking-[-0.02em]'
                : 'text-[length:clamp(56px,6.4vw,84px)] leading-none tracking-[-0.045em]'
            ]"
          >
            {{ fact.value }}<span v-if="fact.unit" class="pb-[0.14em] text-[0.45em] tracking-[-0.02em]">&nbsp;{{ fact.unit }}</span>
          </dd>
          <p class="m-0 max-w-[30ch] text-[15px] text-sl-muted text-pretty">{{ fact.caption }}</p>
        </div>
      </dl>
    </div>
  </section>
</template>

<script>
import { defineComponent } from 'vue'
import reveal from '@/apps/home/directives/reveal'

export default defineComponent({
  name: 'IntroSection',
  directives: { reveal },
  props: {
    facts: {
      type: Array,
      default: () => [
        { label: 'To build', value: 'Free', lit: true, caption: 'No card needed. You build with the AI account you connect, like ChatGPT or Gemini, so we never bill you for AI.' },
        { label: 'Source code', value: 'Open', lit: true, caption: 'Imagi is open source under the MIT license, so you can read it, run it and help shape it.' },
        { label: 'Made for', value: 'Everyone, technical or not', caption: 'Simple sites, full web apps and, later, mobile apps.' }
      ]
    }
  }
})
</script>
