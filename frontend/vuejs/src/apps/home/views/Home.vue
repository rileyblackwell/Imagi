<!--
  Home landing page — "Frame".

  The story, top to bottom: why build with Imagi (your own AI, launching
  when you're ready, open source), then 01 Build (a short brief, then keep
  building by asking) and 02 Deploy, and a closing that mirrors the hero.

  Quiet and spacious: modest type in Instrument Sans, a rounded prompt box,
  and every picture set in a large painted frame with room around it. Small
  pieces of the real app stand in for icons. It follows the site theme — white
  in light, near-black with dusk-coloured frames in dark.

  The page sits on the Spotlight base (shared/styles/spotlight.css, scoped to
  .spotlight) and styles/frame.css restyles it for this page only, so About,
  Terms and Privacy keep their look.
-->
<template>
  <div class="spotlight frame-home home-page">
    <DefaultLayout>
      <div class="relative">
        <HeroSection />
        <OpenSection />
        <FeaturesSection />
        <DeploySection />
        <ClosingSection
          class="fm-closing"
          eyebrow=""
          title="Build your app the open way"
          description="Describe your idea in a sentence, and Imagi starts building it."
          prompt-size="lg"
          :suggestions="suggestions"
          footnote="Build free with your own AI subscription. Pay only when you’re ready to go live."
        />
      </div>
    </DefaultLayout>
  </div>
</template>

<script>
import { defineComponent, onMounted } from 'vue'
import { DefaultLayout } from '@/shared/layouts'
import {
  HeroSection,
  OpenSection,
  FeaturesSection,
  DeploySection,
  ClosingSection
} from '@/apps/home/components/organisms/sections'
import { SUGGESTIONS } from '@/apps/home/components/organisms/sections/HeroSection.vue'
import { checkBackendHealth } from '@/apps/home/services/healthService'
import '@/apps/home/styles/frame.css'

export default defineComponent({
  name: 'HomePage',
  components: {
    DefaultLayout,
    HeroSection,
    OpenSection,
    FeaturesSection,
    DeploySection,
    ClosingSection
  },
  setup() {
    onMounted(async () => {
      try {
        const health = await checkBackendHealth()
        console.log(`Health check passed: ${health.status}, database: ${health.database}`)
      } catch (error) {
        console.error('Health check failed: unable to reach backend', error)
      }
    })

    return { suggestions: SUGGESTIONS }
  }
})
</script>
