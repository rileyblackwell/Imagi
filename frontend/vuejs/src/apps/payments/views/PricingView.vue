<!--
  Pricing — in the Frame look (shared/styles/frame.css, set on
  PaymentLayout's root).

  A quiet opener, then four plans as product panels: Free for building, and
  three paid deploy plans, with Pro edged in ink as the recommended one. A
  comparison table follows the cards, on the same panel. Building is free;
  the paid plans add deploying and a monthly compute allowance for running
  what you deploy. The paid cards' buttons stay disabled unless the backend
  says checkout is on (GET /v1/payments/plans/), in which case they open
  Stripe Checkout for the plan's price. The table's section opens like the
  homepage's: a hairline, then a centred head. Light and dark follow the site
  theme through the --sl-* and --fm-* tokens.
-->
<template>
  <PaymentLayout>
    <div class="pricing-page relative min-h-screen">

      <!-- Opener -->
      <section class="sl-opener">
        <div class="sl-wrap sl-opener__inner">
          <p class="sl-eyebrow pricing-rise">Pricing</p>
          <!-- mt is important: .sl-display zeroes the margin -->
          <h1 class="sl-display sl-h1 pricing-rise !mt-[6px]">
            Free to build. Pay to deploy.
          </h1>
          <p class="sl-lede pricing-rise">
            Build as much as you like for free. When you&rsquo;re ready to put an app online,
            pick a plan that fits.
          </p>
          <p
            v-if="checkoutEnabled && checkoutTestMode"
            class="pricing-chip pricing-rise"
            data-testid="pricing-test-mode"
          >
            <span>Test mode: no real charges</span>
          </p>
        </div>
      </section>

      <div class="sl-wrap">
        <h2 class="sr-only">Plans</h2>
        <!-- Four plans: four across on wide screens, two on tablets, one on phones -->
        <div
          class="tiers mx-auto grid max-w-[76rem] grid-cols-4 items-stretch gap-5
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
      </div>

      <!-- Compare plans: one row per difference, on a product panel.
           On phones each row's label takes a line of its own, with the four
           plans' values under it, so nothing scrolls sideways. The roles are
           spelled out because that layout drops the table's own. -->
      <section class="fm-sec mt-[clamp(104px,14vw,208px)]">
        <div class="sl-wrap">
          <div class="fm-mid">
            <h2 class="sl-display sl-h2">Compare plans</h2>
          </div>
          <div class="compare lit-box">
            <table role="table">
              <caption class="sr-only">What each plan includes</caption>
              <thead role="rowgroup">
                <tr role="row">
                  <th scope="col" role="columnheader"><span class="sr-only">Feature</span></th>
                  <th v-for="plan in plans" :key="plan.id" scope="col" role="columnheader">{{ plan.name }}</th>
                </tr>
              </thead>
              <tbody role="rowgroup">
                <tr v-for="row in compareRows" :key="row.label" role="row">
                  <th scope="row" role="rowheader">{{ row.label }}</th>
                  <td v-for="plan in plans" :key="plan.id" role="cell" class="compare__cell">{{ row.cell(plan) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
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
// plan). `comingSoon` marks the paid plans, whose buttons stay disabled while
// the backend reports checkout off.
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
    limitLabel: 'AI',
    limit: 'Uses the AI account you connect',
    features: [
      'Try out the open-source AI builder',
      'Unlimited projects',
      'Build with your own AI account, like ChatGPT',
      'No deployments',
    ],
    featured: false,
    flag: undefined,
    badge: undefined,
    comingSoon: false,
    compare: { apps: 'None', compute: '—', features: 'Try it out', earlyAccess: false },
  },
  {
    id: 'hobby',
    lookupKey: 'hobby_monthly',
    name: 'Hobby',
    price: 10,
    tagline: 'Get up and going',
    cta: 'Choose Hobby',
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
    cta: 'Choose Pro',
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
    cta: 'Choose Max',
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
  { label: 'Build with your own AI account', cell: () => 'Yes' },
]

const paymentService = new PaymentService()

// Whether the backend will sell the paid plans here, and in which Stripe
// mode. Until it answers (or if it can't be reached) the paid cards' buttons
// stay disabled.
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
/* Test mode, as a quiet chip: the panels' tint, no colour */
.pricing-chip {
  display: inline-flex;
  margin: 4px 0 0;
  padding: 4px 11px;
  border: 1px solid var(--sl-line);
  border-radius: 999px;
  background: var(--sl-chip-bg);
  color: var(--sl-muted);
  font-size: 13px;
  font-weight: 600;
}

/* The comparison table, on the product panel's surface: rows on hairlines,
   each row's label muted on the left, the plans' values beside it. */
.compare {
  border: 1px solid var(--sl-line);
  border-radius: 20px;
  background: var(--sl-surface);
  color: var(--sl-text);
  box-shadow: var(--sl-panel-shadow);
}

.compare table {
  width: 100%;
  border-collapse: collapse;
  text-align: left;
  font-size: 14px;
  line-height: 1.4;
}

.compare th,
.compare td {
  padding: 12px 20px;
}

.compare thead th {
  padding-top: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--sl-line);
  font-size: 14px;
  font-weight: 600;
  color: var(--sl-text);
}

.compare tbody tr + tr {
  border-top: 1px solid var(--sl-line);
}

.compare tbody th {
  font-weight: 400;
  color: var(--sl-muted);
}

.compare__cell {
  font-variant-numeric: tabular-nums;
}

/* Phones: the plans' names head four even columns, and each row stacks its
   label over the four values, so the whole table fits the screen. */
@media (max-width: 720px) {
  .compare table,
  .compare thead,
  .compare tbody {
    display: block;
  }

  .compare tr {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    column-gap: 10px;
    padding: 14px 16px;
  }

  .compare thead tr {
    border-bottom: 1px solid var(--sl-line);
  }

  .compare th,
  .compare td,
  .compare thead th {
    padding: 0;
    border: 0;
  }

  /* The empty corner over the labels: read aloud, but it takes no column */
  .compare thead th:first-child {
    position: absolute;
  }

  .compare tbody th {
    grid-column: 1 / -1;
    margin-bottom: 6px;
    font-size: 13px;
  }

  .compare__cell {
    font-weight: 500;
  }
}

@media (max-width: 360px) {
  .compare tr {
    column-gap: 6px;
    padding-inline: 12px;
  }

  .compare__cell {
    font-size: 12.5px;
  }
}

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
