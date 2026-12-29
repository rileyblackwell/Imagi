<!--
  Closing — a page ends where the home page began: with the same prompt box.
  Pricing (or the page's own sibling) stays one quiet link away. Home, About,
  Terms and Privacy all close here.

  On the home page it mirrors the hero, so the page ends the way it began:
  the headline, the full-size prompt with its starting choices, and the same
  line about what's free (Home passes these in).
-->
<template>
  <section
    class="relative isolate overflow-hidden pb-[clamp(90px,11vw,150px)] pt-[clamp(110px,14vw,190px)] text-center"
  >
    <div class="sl-wrap">
      <div v-reveal class="sl-head">
        <p v-if="eyebrow" class="sl-eyebrow">{{ eyebrow }}</p>
        <h2 class="sl-display sl-h2 !text-[length:clamp(42px,6.4vw,88px)]">
          {{ title }}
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
import { defineComponent } from 'vue'
import reveal from '@/apps/home/directives/reveal'
import IdeaPrompt from '@/apps/home/components/molecules/IdeaPrompt.vue'

export default defineComponent({
  name: 'ClosingSection',
  components: { IdeaPrompt },
  directives: { reveal },
  props: {
    eyebrow: { type: String, default: 'Get started' },
    title: { type: String, default: 'Start building today' },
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
  }
})
</script>
