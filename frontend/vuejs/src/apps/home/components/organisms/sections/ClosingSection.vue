<!--
  Closing — a Spotlight page ends where the home page began: under a
  spotlight, with the same prompt box. Pricing (or the page's own sibling)
  stays one quiet link away. Home, About, Terms and Privacy all close here.

  On the home page it mirrors the hero, so the page ends the way it began:
  a headline with one lit word, the full-size prompt with its starting
  choices, and the same line about what's free (Home passes these in).
-->
<template>
  <section
    class="relative isolate overflow-hidden pb-[clamp(90px,11vw,150px)] pt-[clamp(110px,14vw,190px)] text-center"
  >
    <!-- The light sits over the headline here, not at the top edge. The !
         utilities override .sl-spot / .sl-dots, which set the same properties. -->
    <div
      class="sl-spot
        ![background:radial-gradient(ellipse_38%_48%_at_50%_30%,var(--sl-spot-core)_0%,var(--sl-spot-mid)_45%,transparent_75%),radial-gradient(ellipse_30%_25%_at_50%_100%,var(--sl-spot-wide),transparent_70%)]
        before:!top-0 before:!h-[70%]
        before:![mask-image:radial-gradient(ellipse_50%_60%_at_50%_40%,#000_20%,transparent_75%)]"
      aria-hidden="true"
    ></div>
    <div
      class="sl-dots ![mask-image:radial-gradient(ellipse_45%_50%_at_50%_42%,#000_0%,transparent_75%)]"
      aria-hidden="true"
    ></div>

    <div class="sl-wrap">
      <div v-reveal class="sl-head">
        <p v-if="eyebrow" class="sl-eyebrow">{{ eyebrow }}</p>
        <h2 class="sl-display sl-h2 !text-[length:clamp(42px,6.4vw,88px)]">
          <template v-for="(part, index) in titleParts" :key="index">
            <em v-if="part.lit" class="sl-run">{{ part.text }}</em>
            <template v-else>{{ part.text }}</template>
          </template>
        </h2>
        <p class="sl-lede">{{ description }}</p>
      </div>

      <div
        v-reveal="{ delay: 80 }"
        class="mx-auto mb-0 mt-[34px] text-left"
        :class="promptSize === 'lg' ? 'max-w-[760px]' : 'max-w-[620px]'"
      >
        <IdeaPrompt
          input-id="closing-idea"
          :size="promptSize"
          :suggestions="suggestions"
          :submit-label="primaryButtonText"
        />
      </div>

      <div v-reveal="{ delay: 120 }" class="mt-[26px] flex flex-col items-center gap-[14px] text-[15px] text-sl-muted">
        <router-link
          :to="secondaryButtonTo"
          class="border-b border-b-sl-line-strong pb-[2px] font-semibold text-sl-text [text-decoration:none]
            transition-[border-color] duration-200 ease-[ease] hover:border-b-sl-focus"
        >{{ secondaryButtonText }}</router-link>
        <span>{{ footnote }}</span>
      </div>
    </div>
  </section>
</template>

<script>
import { defineComponent, computed } from 'vue'
import reveal from '@/apps/home/directives/reveal'
import IdeaPrompt from '@/apps/home/components/molecules/IdeaPrompt.vue'

export default defineComponent({
  name: 'ClosingSection',
  components: { IdeaPrompt },
  directives: { reveal },
  props: {
    eyebrow: { type: String, default: 'Get started' },
    title: { type: String, default: 'Start building today' },
    // A word in the title to light in coral, as the hero lights "open"
    titleAccent: { type: String, default: '' },
    promptSize: { type: String, default: 'md', validator: (v) => ['lg', 'md'].includes(v) },
    suggestions: { type: Array, default: () => [] },
    description: {
      type: String,
      default: 'A sentence about your idea is all it takes.'
    },
    primaryButtonText: { type: String, default: 'Start building' },
    secondaryButtonText: { type: String, default: 'See pricing' },
    secondaryButtonTo: { type: [String, Object], default: '/payments/pricing' },
    footnote: { type: String, default: 'Free to build. No card needed.' }
  },
  setup(props) {
    const titleParts = computed(() => {
      const at = props.titleAccent ? props.title.indexOf(props.titleAccent) : -1
      if (at < 0) return [{ text: props.title, lit: false }]
      const end = at + props.titleAccent.length
      return [
        { text: props.title.slice(0, at), lit: false },
        { text: props.titleAccent, lit: true },
        { text: props.title.slice(end), lit: false }
      ].filter((part) => part.text)
    })
    return { titleParts }
  }
})
</script>
