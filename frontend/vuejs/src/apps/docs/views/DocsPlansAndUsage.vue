<template>
  <DocsLayout>
    <div class="max-w-5xl mx-auto">
      <DocsPageHeader
        badge-text="PRICING"
        title="Plans & Usage"
        description="Imagi is free to build with and paid to deploy. Here are the four plans, and how AI usage works today."
      />

      <!-- The plans -->
      <section class="mb-16">
        <h2 class="display display--section">
          Four Plans
        </h2>
        <p class="lede lede--section">
          Building is free on every account. The paid plans are for putting your apps online, and each one includes its
          price in compute to run them. Deploying from Imagi is still being built, so the paid plans aren't on sale yet
          and nothing is charged today.
        </p>
        <div class="rule-cols rule-cols--2">
          <DocsCard
            v-for="plan in plans"
            :key="plan.name"
            :title="plan.title"
          >
            <p class="mb-3">{{ plan.summary }}</p>
            <ul class="space-y-2">
              <li
                v-for="item in plan.items"
                :key="item"
                class="flex items-start gap-2.5"
              >
                <span class="checklist__tick mt-2" aria-hidden="true"></span><span>{{ item }}</span>
              </li>
            </ul>
          </DocsCard>
        </div>
        <p class="mt-8 text-[color:var(--ink-55)] text-lg leading-relaxed transition-colors duration-300">
          The <router-link to="/pricing" class="text-sl-text font-medium border-b border-sl-line-strong hover:border-sl-coral pb-px transition-colors duration-200">pricing page</router-link>
          compares the plans side by side.
        </p>
      </section>

      <!-- AI usage -->
      <section class="mb-16">
        <h2 class="display display--section">
          AI Usage Today
        </h2>
        <div class="rule-cols rule-cols--2">
          <DocsCard title="A weekly allowance">
            For now, each account gets $20 of AI work a week, shared between the Anthropic and OpenAI models. It's a
            rolling 7 days: spend frees up as it ages past a week, so there's no fixed reset day. When the allowance runs
            out, a run in progress stops with its progress saved, and new runs wait until some of it frees up. Agents keep
            working on Imagi's servers after you close the workspace, and the allowance applies there too.
          </DocsCard>
          <DocsCard title="Your own AI accounts (coming soon)">
            Soon you'll be able to connect the AI subscriptions you already pay for, like ChatGPT or Gemini, and build
            with them instead of paying again at API prices. This isn't available yet, and which providers can be
            connected will depend on each provider's own rules.
          </DocsCard>
        </div>
      </section>

      <!-- How usage works -->
      <section class="mb-16">
        <h2 class="display display--section">
          How Usage Works
        </h2>
        <div class="space-y-4 text-[color:var(--ink-55)] text-lg leading-relaxed mb-8 transition-colors duration-300">
          <p>
            Every run is metered in dollars of AI work, at the AI providers' own list prices with no markup. What a run
            costs depends on the model you pick and how hard you ask it to think. A quick edit on the light model costs a
            fraction of a cent; a long build on the flagship model at high reasoning effort costs far more
            (see <router-link to="/docs/models" class="text-sl-text font-medium border-b border-sl-line-strong hover:border-sl-coral pb-px transition-colors duration-200">Models &amp; Reasoning</router-link>).
          </p>
          <p>
            Follow-up messages in a conversation cost less than the first, because the parts of your project the model has
            already read are billed at the providers' lower cached rate. Besides chatting with the agent, creating a project
            (its automatic first build) and voice dictation are metered too.
          </p>
        </div>
        <div class="callout">
          <h3 class="callout__title">
            The Usage panel
          </h3>
          <p class="callout__body">
            In the Build workspace, the Usage button in the chat toolbar shows how much of your weekly allowance is
            used and when the oldest usage frees up. A lighter model or lower reasoning effort makes it go further.
          </p>
        </div>
      </section>

      <!-- Next steps -->
      <section class="mb-16">
        <h2 class="display display--section">
          Next Steps
        </h2>
        <div class="rule-cols rule-cols--2">
          <DocsNavigationCard
            to="/docs/models"
            title="Models & Reasoning"
            description="Learn how model and reasoning choices affect what each run costs."
          />
          <DocsNavigationCard
            to="/docs/building"
            title="Building with AI"
            description="Head back to the workspace and keep building your app."
          />
        </div>
      </section>
    </div>
  </DocsLayout>
</template>

<script setup>
import DocsLayout from '../layouts/DocsLayout.vue';
import { DocsCard, DocsNavigationCard, DocsPageHeader } from '../components';

// Kept in step with the plans on the pricing page (payments/views/PricingView.vue).
const plans = [
  {
    name: 'Free',
    title: 'Free — $0',
    summary: 'Try things out. Available now.',
    items: [
      'The full AI builder, with every model',
      '$20 of AI usage a week, for now',
      'Unlimited projects',
      'No deployments',
    ],
  },
  {
    name: 'Hobby',
    title: 'Hobby — $10 a month (coming soon)',
    summary: 'Enough to get going.',
    items: [
      'Deploy up to 3 apps',
      'Up to $10 a month of compute to run them',
      'The core features to get up and running',
    ],
  },
  {
    name: 'Pro',
    title: 'Pro — $25 a month (coming soon)',
    summary: 'For apps you’re growing.',
    items: [
      'Deploy up to 10 apps',
      'Up to $25 a month of compute to run them',
      'More features, with more added over time',
    ],
  },
  {
    name: 'Max',
    title: 'Max — $100 a month (coming soon)',
    summary: 'Everything Imagi offers.',
    items: [
      'Deploy unlimited apps',
      'Up to $100 a month of compute to run them',
      'The complete suite of Imagi features',
      'Early access to new features',
    ],
  },
];
</script>
