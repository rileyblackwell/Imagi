<!--
  Pricing — on the Spotlight stage.

  A lit opener, then four plans: Free, which is the only one in use today,
  and three paid deploy plans that aren't on sale yet. Building is free;
  the paid plans add deploying and a monthly compute allowance for running
  what you deploy. The paid cards keep a disabled "Coming soon" button: there
  is no checkout, and nothing here touches Stripe. Then how building and
  deploying are paid for. Light and dark come from shared/styles/spotlight.css;
  the editorial wrapper keeps the shared button and checklist markup, re-lit by
  its bridge.
-->
<template>
  <PaymentLayout>
    <div class="editorial pricing-page relative min-h-screen">

      <!-- Opener -->
      <section class="sl-opener !pb-[clamp(36px,5vw,56px)]">
        <div class="sl-spot" aria-hidden="true"></div>
        <div class="sl-dots" aria-hidden="true"></div>
        <div class="sl-wrap sl-opener__inner">
          <p class="sl-eyebrow sl-pill pricing-rise">
            <span class="sl-pip" aria-hidden="true"></span>
            <span>Pricing</span>
          </p>
          <h1 class="sl-display sl-h1 pricing-rise !text-[clamp(44px,7.4vw,96px)]">
            Free to build. Pay to deploy.
          </h1>
          <p class="sl-lede pricing-rise">
            Build as much as you like for free. When you&rsquo;re ready to put an app online,
            pick a plan that fits. Paid plans are coming soon, so everything is free for now.
          </p>
        </div>
      </section>

      <div class="sl-wrap pb-[clamp(72px,9vw,120px)]">
        <h2 class="sr-only">Plans</h2>
        <!-- Four plans: four across on wide screens, two on tablets, one on phones -->
        <div
          class="tiers mx-auto mt-[clamp(16px,3vw,32px)] grid max-w-[76rem] grid-cols-4 gap-5
            max-[1100px]:max-w-[52rem] max-[1100px]:grid-cols-2 max-[640px]:max-w-[26rem] max-[640px]:grid-cols-1"
        >
          <SubscriptionTierCard
            v-for="plan in plans"
            :key="plan.name"
            :name="plan.name"
            :price="plan.price"
            :cta="plan.cta"
            :cta-id="plan.ctaId"
            :limit-label="plan.limitLabel"
            :limit="plan.limit"
            :features="plan.features"
            :is-popular="plan.featured"
            :flag="plan.flag"
            :disabled="plan.comingSoon"
            @start="startBuilding"
          />
        </div>
        <p class="mx-auto mb-0 mt-8 max-w-[640px] text-center text-[15px] text-sl-muted text-pretty">
          Paid plans aren&rsquo;t on sale yet, and nothing is charged today. Plans and limits may
          change before they launch.
        </p>
      </div>

      <!-- How building and deploying are paid for -->
      <section class="sl-sec !pt-0">
        <div class="sl-divider" aria-hidden="true"></div>
        <div
          v-for="(item, i) in howItWorks"
          :key="item.title"
          class="sl-wrap grid gap-5 min-[900px]:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)] min-[900px]:[align-items:start] min-[900px]:gap-16"
          :class="i === 0 ? 'pt-[clamp(64px,8vw,110px)]' : 'pt-[clamp(48px,6vw,80px)]'"
        >
          <div class="flex flex-col gap-4">
            <p class="sl-eyebrow"><span class="sl-grad-text">{{ String(i + 1).padStart(2, '0') }}</span><span>{{ item.eyebrow }}</span></p>
            <h2 class="sl-display text-[clamp(34px,4.4vw,54px)] leading-[1.02] tracking-[-0.03em]">
              {{ item.title }}
            </h2>
          </div>
          <p class="sl-lede pt-1.5">{{ item.body }}</p>
        </div>
      </section>
    </div>
  </PaymentLayout>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/shared/stores/auth'
import PaymentLayout from '../layouts/PaymentLayout.vue'
import SubscriptionTierCard from '../components/molecules/cards/SubscriptionTierCard/SubscriptionTierCard.vue'

const router = useRouter()
const authStore = useAuthStore()

// Free mirrors the backend's only live plan (Payments' services/plans.py):
// $20 a week of metered usage, no project limit. The paid deploy plans exist
// only on this page for now: no backend plan, no Stripe price, no checkout.
// Each paid plan includes its own price in monthly compute for deployments,
// and features step up by plan: Max gets them all plus early access.
const plans = [
  {
    name: 'Free',
    price: 0,
    cta: 'Start building',
    ctaId: 'pricing-start-building',
    limitLabel: 'AI usage',
    limit: '$20 a week included for now',
    features: [
      'Try out the open-source AI builder',
      'Unlimited projects',
      'Connect your own AI accounts (coming soon)',
      'No deployments',
    ],
    featured: true,
    flag: 'Available now',
    comingSoon: false,
  },
  {
    name: 'Hobby',
    price: 10,
    cta: 'Coming soon',
    ctaId: 'pricing-hobby',
    limitLabel: 'Compute',
    limit: 'Up to $10 a month',
    features: [
      'Deploy up to 3 apps',
      'Up to $10 a month of compute to run them',
      'The core features to get up and running',
    ],
    featured: false,
    comingSoon: true,
  },
  {
    name: 'Pro',
    price: 25,
    cta: 'Coming soon',
    ctaId: 'pricing-pro',
    limitLabel: 'Compute',
    limit: 'Up to $25 a month',
    features: [
      'Deploy up to 10 apps',
      'Up to $25 a month of compute to run them',
      'More features, with more added over time',
    ],
    featured: false,
    comingSoon: true,
  },
  {
    name: 'Max',
    price: 100,
    cta: 'Coming soon',
    ctaId: 'pricing-max',
    limitLabel: 'Compute',
    limit: 'Up to $100 a month',
    features: [
      'Deploy unlimited apps',
      'Up to $100 a month of compute to run them',
      'The complete suite of Imagi features',
      'Early access to new features',
    ],
    featured: false,
    comingSoon: true,
  },
]

const howItWorks = [
  {
    eyebrow: 'Building',
    title: 'Building is free',
    body: 'Building uses AI. Today every account includes $20 of AI usage a week across Claude and OpenAI models, on a rolling 7 days, and the Usage panel in the builder shows how much you’ve used. Soon you’ll connect AI accounts you already pay for, like ChatGPT or Gemini, and build on those plans instead.',
  },
  {
    eyebrow: 'Deploying',
    title: 'You pay to go live',
    body: 'Paid plans cover putting your apps online, hosted on Railway. Each plan includes a monthly compute allowance: the servers and databases your deployed apps run on. Deploying isn’t available yet, and nothing is charged until it is.',
  },
]

// Nothing to buy yet: new visitors sign up, signed-in users go into the app.
function startBuilding() {
  router.push(authStore.isAuthenticated ? { path: '/' } : { path: '/auth/register' })
}
</script>

<style scoped>
/* The opener's staggered rise: keyframes stay in CSS (scoped names are hashed). */
.pricing-rise {
  animation: pricing-rise 0.8s cubic-bezier(0.22, 1, 0.36, 1) both;
}

.pricing-rise:nth-child(2) { animation-delay: 60ms; }
.pricing-rise:nth-child(3) { animation-delay: 120ms; }
.pricing-rise:nth-child(4) { animation-delay: 180ms; }

@keyframes pricing-rise {
  from { opacity: 0; transform: translateY(16px); }
  to { opacity: 1; transform: none; }
}

@media (prefers-reduced-motion: reduce) {
  .pricing-rise { animation: none; }
}
</style>
