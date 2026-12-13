<template>
  <!-- A plan card on the Spotlight stage. The plans are quiet cards; the
       recommended one stands in the light, edged with the glowing gradient of
       the home page's prompt bar. -->
  <div
    class="tier relative flex min-w-0 flex-col rounded-[22px] border pt-[30px] px-7 pb-7
      [transition:border-color_0.25s_ease,transform_0.25s_ease] hover:-translate-y-0.5
      max-[560px]:pt-6 max-[560px]:px-[22px] max-[560px]:pb-[22px]
      motion-reduce:[transition:none] motion-reduce:hover:transform-none"
    :class="isPopular
      ? 'tier--featured border-transparent [background:var(--sl-prompt-bg)_padding-box,var(--sl-prompt-edge)_border-box] shadow-sl-prompt'
      : 'border-sl-line hover:border-sl-line-strong bg-sl-card-bg shadow-sl-card'"
  >
    <!-- Name, and the one mark that distinguishes the recommended plan. A
         plan that isn't featured can still carry a quiet status tag. -->
    <div class="flex min-h-7 items-center justify-between gap-4">
      <h3 class="tier__name m-0 font-sl-display text-[22px] font-bold tracking-[-0.02em] text-sl-text">{{ name }}</h3>
      <span
        v-if="isPopular"
        class="tier__flag whitespace-nowrap rounded-[999px] border border-sl-warm-line bg-sl-chip-bg px-2.5 py-1
          text-[10.5px] font-[650] uppercase tracking-[0.14em] text-sl-coral"
      >{{ flag ?? 'Most popular' }}</span>
      <span
        v-else-if="badge"
        class="tier__badge whitespace-nowrap rounded-[999px] border border-sl-line bg-sl-chip-bg px-2.5 py-1
          text-[10.5px] font-[650] uppercase tracking-[0.14em] text-sl-muted"
      >{{ badge }}</span>
    </div>

    <!-- Who the plan is for, in a few words -->
    <p v-if="tagline" class="tier__tagline mb-0 mt-1.5 text-[15px] text-sl-muted">{{ tagline }}</p>

    <!-- Price -->
    <p
      class="mt-[18px] font-sl-display text-[clamp(44px,4.6vw,56px)] font-extrabold leading-none tracking-[-0.04em]
        tabular-nums text-sl-text [font-variation-settings:'opsz'_96]"
    >
      ${{ price }}<span class="ml-[0.4rem] font-sl-body text-[15px] font-medium tracking-normal text-sl-faint">/month</span>
    </p>

    <!-- The plan's headline allowance, when it has one -->
    <dl
      v-if="limit ?? weeklyLimit"
      class="tier__limits mt-[22px] rounded-[14px] border border-sl-line bg-sl-chip-bg px-4 py-3.5"
    >
      <div>
        <dt class="text-[11px] font-semibold uppercase tracking-[0.16em] text-sl-faint">{{ limitLabel ?? 'Per week' }}</dt>
        <dd class="mt-1 text-[15.5px] font-semibold text-sl-text">{{ limit ?? weeklyLimit }}</dd>
      </div>
    </dl>

    <!-- `!mt-6` beats `.editorial .checklist`'s `margin-top: auto`: the CTA
         below owns the auto margin, so the buttons line up across plans
         regardless of how many features each one lists. -->
    <ul class="checklist !mt-6 mb-7 text-sl-muted">
      <li v-for="feature in features" :key="feature">
        <span class="checklist__tick" aria-hidden="true"></span>
        <span>{{ feature }}</span>
      </li>
    </ul>

    <!-- A plan that isn't on sale yet keeps its button, disabled, so the
         cards still line up and it's plain that nothing can be bought. -->
    <button
      :id="ctaId"
      type="button"
      class="tier__cta mt-auto w-full justify-center disabled:cursor-not-allowed disabled:opacity-55"
      :class="isPopular ? 'btn-primary' : 'btn-outline'"
      :disabled="disabled"
      @click="$emit('start')"
    >
      {{ cta ?? 'Get started' }}
    </button>
  </div>
</template>

<script setup lang="ts">
// A plan card. Only Free can be used today; the paid deploy plans are shown
// with a disabled button until they go on sale. There is no checkout here.
defineProps<{
  name: string
  price: number
  /** The headline allowance and its label, e.g. "Compute" / "Up to $10 a month". */
  limit?: string
  limitLabel?: string
  /** Older name for `limit`, labelled "Per week". */
  weeklyLimit?: string
  features: string[]
  /** For a plan that isn't available yet: the button shows but can't be pressed. */
  disabled?: boolean
  cta?: string
  ctaId?: string
  isPopular?: boolean
  // The featured card's flag; "Most popular" unless the page names it.
  flag?: string
  /** A quiet status tag for a plan that isn't featured, e.g. "Available now". */
  badge?: string
  /** Who the plan is for, in a few words. */
  tagline?: string
}>()

defineEmits<{
  start: []
}>()
</script>
