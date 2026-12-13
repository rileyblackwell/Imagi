<!--
  Connect your AI accounts: the first screen on the way into the product.

  The router guard sends a signed-in person here on the way into the product
  whenever they have no AI account connected (utils/aiSetup.ts). Once one is
  connected they never see it, and accounts are managed in Settings > AI
  accounts, which shows the same cards. A lit opener says why (Imagi builds
  with your own ChatGPT plan, so you don't pay twice), then the cards, then
  the way on: one lit Continue to Imagi and a quiet Skip for now, which let
  them into their projects for this visit. Connecting ChatGPT goes to its
  sign-in page and comes back to their projects.
-->
<template>
  <div class="spotlight ai-setup-page">
  <DefaultLayout>
    <div class="editorial relative">
      <section class="sl-opener !pb-[clamp(32px,4.5vw,52px)]">
        <div class="sl-spot" aria-hidden="true"></div>
        <div class="sl-dots" aria-hidden="true"></div>
        <div class="sl-wrap sl-opener__inner">
          <p class="sl-eyebrow sl-pill rise-item">
            <span class="sl-pip" aria-hidden="true"></span>
            <span>Before you build</span>
          </p>
          <h1 class="sl-display sl-h1 rise-item !text-[clamp(40px,6.4vw,80px)]" style="animation-delay: 60ms">
            Connect your <em class="sl-run">AI</em> accounts
          </h1>
          <p class="sl-lede rise-item" style="animation-delay: 120ms">
            Imagi builds with your own ChatGPT plan, so you don't pay twice for the same AI.
          </p>
        </div>
      </section>

      <div class="sl-wrap pb-[clamp(72px,9vw,120px)]">
        <div class="mx-auto max-w-[40rem] rise-item" style="animation-delay: 160ms">
          <h2 class="sr-only">Your AI accounts</h2>
          <AiAccountList heading-tag="h3" return-to="/imagi/connect" />

          <div class="mt-10 pt-8 border-t border-sl-line flex flex-col items-center gap-4 text-center">
            <div class="flex flex-wrap items-center justify-center gap-3">
              <button id="ai-setup-continue" type="button" :class="litBtn" @click="finish">
                Continue to Imagi
              </button>
              <button id="ai-setup-skip" type="button" :class="quietBtn" @click="finish">
                Skip for now
              </button>
            </div>
            <p :class="note">
              You can change this later in
              <router-link
                :to="{ name: 'settings', params: { section: 'ai-accounts' } }"
                class="text-sl-text underline underline-offset-4 decoration-sl-line-strong hover:decoration-sl-text rounded-sm focus-ring"
              >Settings</router-link>.
            </p>
          </div>
        </div>
      </div>
    </div>
  </DefaultLayout>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { DefaultLayout } from '@/shared/layouts'
import { useAuthStore } from '@/shared/stores/auth'
import AiAccountList from '../components/AiAccountList.vue'
import { skipAiSetupForNow } from '../utils/aiSetup'
import { litBtn, quietBtn, note } from '../styles'

defineOptions({ name: 'AiSetup' })

const router = useRouter()
const auth = useAuthStore()

function finish() {
  skipAiSetupForNow(auth.user)
  router.push({ name: 'projects' })
}
</script>
