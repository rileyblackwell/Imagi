<!--
  Pricing — on the Spotlight stage.

  A lit opener, then four plans: Free, which is the only one in use today,
  and three paid deploy plans that aren't on sale yet, with Pro standing in
  the light as the recommended one. A comparison table follows the cards. Building is free;
  the paid plans add deploying and a monthly compute allowance for running
  what you deploy. The paid cards keep a disabled "Coming soon" button unless
  the backend says checkout is on (GET /v1/payments/plans/), in which case
  they open Stripe Checkout for the plan's price. Then how building and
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
            pick a plan that fits.<template v-if="!checkoutEnabled"> Paid plans are coming soon, so everything is free for now.</template>
          </p>
          <p
            v-if="checkoutEnabled && checkoutTestMode"
            class="sl-eyebrow sl-pill pricing-rise mx-auto mt-5"
            data-testid="pricing-test-mode"
          >
            <span>Test mode: no real charges</span>
          </p>
        </div>
      </section>

      <div class="sl-wrap pb-[clamp(72px,9vw,120px)]">
        <h2 class="sr-only">Plans</h2>
        <!-- Four plans: four across on wide screens, two on tablets, one on phones -->
        <div
          class="tiers mx-auto mt-[clamp(16px,3vw,32px)] grid max-w-[76rem] grid-cols-4 items-stretch gap-5
            max-[1100px]:max-w-[52rem] max-[1100px]:grid-cols-2 max-[640px]:max-w-[26rem] max-[640px]:grid-cols-1
            max-[640px]:gap-4"
        >
          <SubscriptionTierCard
            v-for="plan in plans"
            :key="plan.name"
            :name="plan.name"
            :price="plan.price"
            :cta="ctaFor(plan)"
            :cta-id="plan.ctaId"
            :limit-label="plan.limitLabel"
            :limit="plan.limit"
            :features="plan.features"
            :is-popular="plan.featured"
            :flag="plan.flag"
            :badge="plan.badge"
            :tagline="plan.tagline"
            :disabled="isDisabled(plan)"
            @start="choosePlan(plan)"
          />
        </div>
        <p
          v-if="checkoutError"
          role="alert"
          class="mx-auto mb-0 mt-8 max-w-[640px] text-center text-[15px] text-sl-bad text-pretty"
          data-testid="pricing-checkout-error"
        >{{ checkoutError }}</p>
        <p
          v-else-if="!checkoutEnabled"
          class="mx-auto mb-0 mt-8 max-w-[640px] text-center text-[15px] text-sl-muted text-pretty"
        >
          Paid plans aren&rsquo;t on sale yet, and nothing is charged today. Plans and limits may
          change before they launch.
        </p>

        <!-- Compare plans: one row per difference. Scrolls sideways on phones
             rather than squeezing four columns into a narrow screen. -->
        <div class="mx-auto mt-[clamp(56px,7vw,96px)] max-w-[76rem]">
          <h2 class="sl-display m-0 text-center text-[clamp(28px,3.4vw,40px)] leading-[1.08] tracking-[-0.03em]">
            Compare plans
          </h2>
          <div class="compare mt-8 overflow-x-auto rounded-[18px] border border-sl-line bg-sl-card-bg shadow-sl-card">
            <table class="w-full min-w-[640px] border-collapse text-left text-[15px]">
              <caption class="sr-only">What each plan includes</caption>
              <thead>
                <tr class="border-b border-b-sl-line">
                  <th scope="col" class="px-5 py-4 font-semibold text-sl-muted"><span class="sr-only">Feature</span></th>
                  <th
                    v-for="plan in plans"
                    :key="plan.id"
                    scope="col"
                    class="px-5 py-4 font-sl-display text-[17px] font-bold tracking-[-0.01em]"
                    :class="plan.featured ? 'text-sl-coral' : 'text-sl-text'"
                  >{{ plan.name }}</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="(row, r) in compareRows"
                  :key="row.label"
                  :class="{ 'border-t border-t-sl-line': r > 0 }"
                >
                  <th scope="row" class="px-5 py-3.5 font-medium text-sl-muted">{{ row.label }}</th>
                  <td
                    v-for="plan in plans"
                    :key="plan.id"
                    class="compare__cell px-5 py-3.5 tabular-nums text-sl-text"
                  >{{ row.cell(plan) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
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
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/shared/stores/auth'
import PaymentService from '../services/payment_service'
import PaymentLayout from '../layouts/PaymentLayout.vue'
import SubscriptionTierCard from '../components/molecules/cards/SubscriptionTierCard/SubscriptionTierCard.vue'

const router = useRouter()
const authStore = useAuthStore()

// These mirror the backend plan registry (Payments' services/plans.py): Free
// has $20 a week of metered usage and no project limit; each paid plan
// includes its own price in monthly compute for deployments, and features
// step up by plan: Max gets them all plus early access. `lookupKey` is the
// Stripe price lookup_key checkout buys (the backend maps it back to the
// plan). `comingSoon` holds while the backend reports checkout off.
// `compare` feeds the comparison table under the cards.
const plans = [
  {
    id: 'free',
    lookupKey: undefined as string | undefined,
    name: 'Free',
    price: 0,
    tagline: 'Try things out',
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
    featured: false,
    flag: undefined,
    badge: 'Available now',
    comingSoon: false,
    compare: { apps: 'None', compute: '—', features: 'Try it out', earlyAccess: false },
  },
  {
    id: 'hobby',
    lookupKey: 'hobby_monthly',
    name: 'Hobby',
    price: 10,
    tagline: 'Get up and going',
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
    flag: undefined,
    badge: undefined,
    comingSoon: true,
    compare: { apps: 'Up to 3', compute: '$10', features: 'Core', earlyAccess: false },
  },
  {
    id: 'pro',
    lookupKey: 'pro_monthly',
    name: 'Pro',
    price: 25,
    tagline: 'For apps you’re growing',
    cta: 'Coming soon',
    ctaId: 'pricing-pro',
    limitLabel: 'Compute',
    limit: 'Up to $25 a month',
    features: [
      'Deploy up to 10 apps',
      'Up to $25 a month of compute to run them',
      'More features, with more added over time',
    ],
    featured: true,
    flag: 'Recommended',
    badge: undefined,
    comingSoon: true,
    compare: { apps: 'Up to 10', compute: '$25', features: 'More', earlyAccess: false },
  },
  {
    id: 'max',
    lookupKey: 'max_monthly',
    name: 'Max',
    price: 100,
    tagline: 'Everything Imagi offers',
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
    flag: undefined,
    badge: undefined,
    comingSoon: true,
    compare: { apps: 'Unlimited', compute: '$100', features: 'Complete suite', earlyAccess: true },
  },
]

type Plan = (typeof plans)[number]

// The comparison table's rows, read from each plan's `compare`.
const compareRows: { label: string; cell: (plan: Plan) => string }[] = [
  { label: 'Price per month', cell: (plan) => '$' + plan.price },
  { label: 'Apps you can deploy', cell: (plan) => plan.compare.apps },
  { label: 'Compute included each month', cell: (plan) => plan.compare.compute },
  { label: 'Imagi features', cell: (plan) => plan.compare.features },
  { label: 'Early access to new features', cell: (plan) => (plan.compare.earlyAccess ? 'Yes' : '—') },
  { label: 'Your own AI accounts (coming soon)', cell: () => 'Yes' },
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

const paymentService = new PaymentService()

// Whether the backend will sell the paid plans here, and in which Stripe
// mode. Until it answers (or if it can't be reached) the paid cards stay
// "Coming soon".
const checkoutEnabled = ref(false)
const checkoutTestMode = ref(false)
const checkoutError = ref('')
const pendingPlan = ref<string | null>(null)

onMounted(async () => {
  try {
    const config = await paymentService.getPlansConfig()
    checkoutEnabled.value = config.checkout.enabled === true
    checkoutTestMode.value = config.checkout.test_mode === true
  } catch {
    checkoutEnabled.value = false
  }
})

function isPaid(plan: Plan) {
  return Boolean(plan.lookupKey)
}

function isDisabled(plan: Plan) {
  if (!isPaid(plan)) return false
  return !checkoutEnabled.value || pendingPlan.value !== null
}

function ctaFor(plan: Plan) {
  if (!isPaid(plan)) return plan.cta
  if (!checkoutEnabled.value) return 'Coming soon'
  if (pendingPlan.value === plan.id) return 'Opening checkout…'
  return `Choose ${plan.name}`
}

// Free: new visitors sign up, signed-in users go into the app.
function startBuilding() {
  router.push(authStore.isAuthenticated ? { path: '/' } : { path: '/auth/register' })
}

// A paid plan: sign in first, then Stripe Checkout. Someone already paying
// moves to the new plan on the subscription they have, after confirming,
// since Stripe charges the prorated difference straight away.
async function choosePlan(plan: Plan) {
  if (!isPaid(plan)) {
    startBuilding()
    return
  }
  if (!checkoutEnabled.value || pendingPlan.value) return
  if (!authStore.isAuthenticated) {
    router.push({ name: 'login', query: { redirect: '/payments/pricing' } })
    return
  }
  checkoutError.value = ''
  pendingPlan.value = plan.id
  try {
    const session = await paymentService.createCheckoutSession({ lookup_key: plan.lookupKey as string })
    window.location.assign(session.checkout_url)
    return
  } catch (err: any) {
    if (err?.code === 'subscription_exists') {
      const ok = window.confirm(
        `Switch to ${plan.name} at $${plan.price} a month? Stripe charges or credits the difference for the rest of this month.`
      )
      if (ok) {
        try {
          await paymentService.changePlan(plan.lookupKey as string)
          router.push({ path: '/payments/success', query: { changed: plan.id } })
          return
        } catch (changeErr: any) {
          checkoutError.value = changeErr?.message || "Your plan couldn't be changed."
        }
      }
    } else {
      checkoutError.value = err?.message || "Checkout couldn't be opened. Please try again."
    }
  } finally {
    pendingPlan.value = null
  }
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
