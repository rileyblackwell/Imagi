<!--
  Connect your AI accounts: the first screen on the way into the product.

  The router guard sends a signed-in person here on the way into the product
  whenever they have no AI account connected (utils/aiSetup.ts). Once one is
  connected they never see it, and accounts are managed in Settings > AI
  accounts, which shows the same panel. In the Frame look: a
  quiet opener says why (Imagi builds with your own ChatGPT plan, so you
  don't pay twice), then the Your AI accounts panel, then the way on: an ink
  Continue to Imagi and a second button, Skip for now, which let them into their
  projects for this visit, or on to the create page when they typed an idea on
  the home page to get here. Connecting ChatGPT goes to its
  sign-in page and comes back to their projects.
-->
<template>
  <div class="frame ai-setup-page">
  <DefaultLayout>
    <div class="relative">
      <section class="sl-opener ai-setup__opener">
        <div class="sl-wrap sl-opener__inner">
          <p class="sl-eyebrow rise-item">Before you build</p>
          <!-- mt is important: .sl-display zeroes the margin -->
          <h1 class="sl-display sl-h1 rise-item !mt-[6px]" style="animation-delay: 60ms">
            Connect your AI accounts
          </h1>
          <p class="sl-lede rise-item" style="animation-delay: 120ms">
            Imagi builds with your own ChatGPT plan, so you don't pay twice for the same AI.
          </p>
        </div>
      </section>

      <div class="sl-wrap pb-[clamp(104px,14vw,208px)]">
        <div class="ai-setup__body rise-item" style="animation-delay: 160ms">
          <AiAccountList heading-tag="h3" return-to="/imagi/connect">
            <template #title>
              <h2 class="ai-accounts__title">Your AI accounts</h2>
            </template>
          </AiAccountList>

          <div class="ai-setup__next">
            <div class="flex flex-wrap items-center gap-2.5 max-[560px]:w-full">
              <button id="ai-setup-continue" type="button" class="btn max-[560px]:flex-1" @click="finish">
                Continue to Imagi
              </button>
              <button id="ai-setup-skip" type="button" class="btn btn--second max-[560px]:flex-1" @click="finish">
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
import { peekPendingIdea } from '@/apps/home/utils/pendingIdea'
import { skipAiSetupForNow } from '../utils/aiSetup'
import { note } from '../styles'
import './ai-setup.css'

defineOptions({ name: 'AiSetup' })

const router = useRouter()
const auth = useAuthStore()

function finish() {
  skipAiSetupForNow(auth.user)
  router.push({ name: peekPendingIdea() ? 'project-create' : 'projects' })
}
</script>
