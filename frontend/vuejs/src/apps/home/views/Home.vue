<!--
  Home landing page — "Spotlight".

  The story, top to bottom: what Imagi is, why it's different (open source,
  your own AI accounts, simple deploys), then 01 Create, 02 Build and
  03 Deploy, which is still being built and says so.

  A lit stage: warm coral-to-amber light falls from above, the prompt sits in
  it like a command bar, and the real product screenshots further down are lit
  like objects on stage. It follows the site theme — a blue-black floor in
  dark, a warm daylight floor in light.

  The tokens and shared primitives for both themes live in
  shared/styles/spotlight.css, scoped to .spotlight.
-->
<template>
  <div class="spotlight home-page">
    <DefaultLayout>
      <div class="relative">
        <HeroSection />
        <IntroSection />
        <div class="sl-divider" aria-hidden="true"></div>
        <OpenSection />
        <div class="sl-divider" aria-hidden="true"></div>
        <StartSection />
        <div class="sl-divider" aria-hidden="true"></div>
        <FeaturesSection />
        <div class="sl-divider" aria-hidden="true"></div>
        <DeploySection />
        <ClosingSection />
      </div>
    </DefaultLayout>
  </div>
</template>

<script>
import { defineComponent, onMounted } from 'vue'
import { DefaultLayout } from '@/shared/layouts'
import {
  HeroSection,
  IntroSection,
  OpenSection,
  StartSection,
  FeaturesSection,
  DeploySection,
  ClosingSection
} from '@/apps/home/components/organisms/sections'
import { checkBackendHealth } from '@/apps/home/services/healthService'

export default defineComponent({
  name: 'HomePage',
  components: {
    DefaultLayout,
    HeroSection,
    IntroSection,
    OpenSection,
    StartSection,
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
  }
})
</script>
