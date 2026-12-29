<!-- A plan card in the Frame look: a flat product panel with one hairline
     and a soft drop, rows on hairlines, and an ink pill button. The
     recommended plan is edged in ink and carries a small label. -->
<template>
  <div class="tier lit-box" :class="[`tier--${name.toLowerCase()}`, { 'tier--featured': isPopular }]">
    <!-- Name, and the one mark that distinguishes the recommended plan. A
         plan that isn't featured can still carry a quiet status tag. -->
    <div class="tier__head">
      <h3 class="tier__name">{{ name }}</h3>
      <span v-if="isPopular" class="tier__flag">{{ flag ?? 'Most popular' }}</span>
      <span v-else-if="badge" class="tier__badge">{{ badge }}</span>
    </div>

    <!-- Who the plan is for, in a few words -->
    <p v-if="tagline" class="tier__tagline">{{ tagline }}</p>

    <!-- Price -->
    <p class="tier__price">${{ price }}<span class="tier__per">/month</span></p>

    <!-- The plan's headline allowance, when it has one: an inset field -->
    <dl v-if="limit ?? weeklyLimit" class="tier__limits on-paint">
      <div>
        <dt>{{ limitLabel ?? 'Per week' }}</dt>
        <dd>{{ limit ?? weeklyLimit }}</dd>
      </div>
    </dl>

    <!-- Features, one to a row on a hairline -->
    <ul class="tier__features">
      <li v-for="feature in features" :key="feature">{{ feature }}</li>
    </ul>

    <!-- A plan that isn't on sale yet keeps its button, disabled, so the
         cards still line up and it's plain that nothing can be bought. The
         button takes the card's leftover height, so buttons line up across
         plans whatever the number of features. -->
    <button
      :id="ctaId"
      type="button"
      class="tier__cta"
      :class="{ 'tier__cta--ink': isPopular }"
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

<style scoped>
/* The product panel's shape (shared/styles/frame.css, .fm-panel): the --fm-*
   tokens come from the page's .frame root and follow the
   site theme, so light and dark need no rules of their own. */
.tier {
  display: flex;
  flex-direction: column;
  min-width: 0;
  padding: 20px;
  border: 1px solid var(--sl-line);
  border-radius: 20px;
  background: var(--sl-surface);
  color: var(--sl-text);
  box-shadow: var(--sl-panel-shadow);
  font-size: 14px;
  line-height: 1.4;
  text-align: left;
}

/* The recommended plan: a quiet ink edge, no light */
.tier--featured {
  border-color: var(--sl-text);
}

.tier__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  min-height: 24px;
}

.tier__name {
  margin: 0;
  font-family: var(--sl-font);
  font-size: 15px;
  font-weight: 600;
  letter-spacing: -0.005em;
  color: var(--sl-text);
}

.tier__flag,
.tier__badge {
  padding: 3px 9px;
  border-radius: 999px;
  background: var(--sl-chip-bg);
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
}

.tier__flag {
  background: var(--day-asks);
  color: var(--day-ink);
}

.tier__badge {
  color: var(--sl-muted);
}

.tier__tagline {
  margin: 2px 0 0;
  font-size: 13px;
  color: var(--sl-muted);
}

.tier__price {
  margin: 18px 0 0;
  font-family: var(--sl-font);
  font-size: clamp(36px, 3.4vw, 44px);
  font-weight: 500;
  line-height: 1;
  letter-spacing: -0.04em;
  font-variant-numeric: tabular-nums;
  color: var(--sl-text);
}

.tier__per {
  margin-left: 4px;
  font-family: var(--sl-font);
  font-size: 13px;
  font-weight: 500;
  letter-spacing: 0;
  color: var(--sl-muted);
}

/* The allowance, on one of the painted frames' daylights: one per plan */
.tier__limits {
  margin: 18px 0 0;
  padding: 10px 12px;
  border-radius: 12px;
  background: var(--fm-art-sky);
}

.tier--hobby .tier__limits { background: var(--fm-art-peach); }
.tier--pro .tier__limits { background: var(--fm-art-dawn); }
.tier--max .tier__limits { background: var(--fm-art-lilac); }

.tier__limits dt {
  font-size: 12.5px;
  color: var(--sl-muted);
}

.tier__limits dd {
  margin: 2px 0 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--sl-text);
}

.tier__features {
  margin: 14px 0 20px;
  padding: 0;
  list-style: none;
}

.tier__features li {
  padding: 9px 0;
  border-top: 1px solid var(--sl-line);
  font-size: 13.5px;
  color: var(--sl-text);
  text-wrap: pretty;
}

.tier__features li:first-child {
  border-top: 0;
}

/* The panel's pill: quiet (hairline) by default, ink on the recommended plan */
.tier__cta {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-height: 32px;
  margin-top: auto;
  padding: 0 14px;
  border: 1px solid var(--sl-line);
  border-radius: 999px;
  background: transparent;
  color: var(--sl-text);
  font-family: var(--sl-font);
  font-size: 13px;
  font-weight: 600;
  transition: border-color 0.18s ease, opacity 0.18s ease;
}

.tier__cta:hover:not(:disabled) {
  border-color: var(--sl-line-strong);
}

.tier__cta--ink {
  border-color: var(--sl-text);
  background: var(--sl-text);
  color: var(--sl-bg);
}

.tier__cta--ink:hover:not(:disabled) {
  border-color: var(--sl-text);
  opacity: 0.88;
}

.tier__cta:focus-visible {
  outline: 2px solid var(--sl-focus);
  outline-offset: 2px;
}

.tier__cta:disabled {
  cursor: not-allowed;
  opacity: 0.45;
}

/* Phones: a little less padding, and a taller button for a thumb */
@media (max-width: 560px) {
  .tier {
    padding: 16px;
  }

  .tier__cta {
    min-height: 40px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .tier__cta {
    transition: none;
  }
}
</style>
