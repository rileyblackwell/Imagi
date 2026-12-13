<!--
  Terms of service.

  Long-form legal text on the Spotlight stage: a lit opener, then the
  editorial prose measure (a hairline before each section, no cards), re-lit
  by the bridge in shared/styles/spotlight.css.
-->
<template>
  <div class="spotlight legal-page">
  <DefaultLayout>
    <div class="editorial relative min-h-screen">
      <div class="relative">

        <!-- Opener (the ! utilities override .sl-opener's padding and .sl-h1's size) -->
        <section class="sl-opener !pb-[clamp(40px,6vw,72px)]">
          <div class="sl-spot" aria-hidden="true"></div>
          <div class="sl-dots" aria-hidden="true"></div>
          <div class="sl-wrap sl-opener__inner">
            <p class="sl-eyebrow sl-pill legal-rise"><span class="sl-pip" aria-hidden="true"></span>Legal</p>
            <h1 class="sl-display sl-h1 !text-[length:clamp(44px,7.4vw,96px)] legal-rise">Terms of Service</h1>
            <p class="sl-lede legal-rise">
              The agreement between you and Imagi covering accounts, acceptable use, payment, and the limits of the service.
            </p>
            <p
              class="legal-updated legal-rise mx-0 mb-0 mt-1 rounded-[999px] border border-sl-line px-3 py-[6px] text-[13px]
                text-sl-faint"
            >Last updated: December 13, 2026</p>
          </div>
        </section>

        <!-- Sections -->
        <section class="relative pt-2 pb-20 md:pb-28">
          <nav aria-label="On this page" class="prose-shell mb-10">
            <p class="mb-3 text-[11px] font-semibold uppercase tracking-[0.18em] text-sl-faint">On this page</p>
            <ol class="m-0 flex flex-wrap gap-2 p-0 list-none">
              <li v-for="section in sections" :key="section.badge">
                <a
                  :href="`#${sectionId(section.badge)}`"
                  class="inline-flex items-center gap-1.5 rounded-full border border-sl-line bg-sl-chip-bg px-3 py-1.5 text-[13px] font-medium text-sl-muted transition-colors duration-200 hover:border-sl-line-strong hover:bg-sl-chip-bg-hover hover:text-sl-text"
                >
                  <span class="text-[11px] font-semibold tabular-nums text-sl-coral">{{ sectionNum(section.badge) }}</span>
                  <span>{{ parseBadge(section.badge).title }}</span>
                </a>
              </li>
            </ol>
          </nav>

          <div class="prose-shell prose">
            <template v-for="section in sections" :key="section.badge">
              <h2 :id="sectionId(section.badge)" class="scroll-mt-20">
                <span class="sec-num">{{ parseBadge(section.badge).eyebrow }}</span>
                {{ parseBadge(section.badge).title }}
              </h2>
              <p v-if="section.description">{{ section.description }}</p>

              <template v-if="section.items">
                <template v-for="item in section.items" :key="item.title">
                  <h3>{{ item.title }}</h3>
                  <p>{{ item.text }}</p>
                </template>
              </template>
            </template>
          </div>
        </section>

        <ClosingSection
          title="Ready to start?"
          description="Describe what you want to build, and have a working web app the same afternoon — with the tools to market, sell and run it in the same project."
          primary-button-text="Start building"
          secondary-button-text="Privacy Policy"
          secondary-button-to="/privacy"
        />
      </div>
    </div>
  </DefaultLayout>
  </div>
</template>

<script>
import { defineComponent } from 'vue'
import { DefaultLayout } from '@/shared/layouts'
import { ClosingSection } from '@/apps/home/components/organisms/sections'

export default defineComponent({
  name: 'TermsOfService',
  components: {
    DefaultLayout,
    ClosingSection
  },
  setup() {
    // Split a badge like "1. Introduction" into an eyebrow label and a title.
    const parseBadge = (badge) => {
      const match = badge.match(/^(\d+)\.\s*(.+)$/)
      if (match) {
        return {
          eyebrow: `Section ${match[1].padStart(2, '0')}`,
          title: match[2]
        }
      }
      return { eyebrow: 'Additional Terms', title: badge }
    }

    const sectionNum = (badge) => {
      const match = badge.match(/^(\d+)\./)
      return match ? match[1].padStart(2, '0') : '—'
    }

    const sectionId = (badge) => {
      const match = badge.match(/^(\d+)\./)
      return match
        ? `section-${match[1].padStart(2, '0')}`
        : `section-${badge.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`
    }

    const sections = [
      {
        badge: '1. Agreement',
        description: 'These terms are an agreement between you and Imagi for your use of the Imagi website and product. By creating an account or using Imagi, you agree to these terms and to our Privacy Policy. You must be at least 18, or the age of majority where you live. If you use Imagi for a business, you agree to these terms on its behalf and confirm you are allowed to.'
      },
      {
        badge: '2. The Service',
        description: 'Imagi lets you build a web app by chatting with AI agents that write its code and show it in a live preview, and offers business tools, Sell, Market and Operate, to help run what you build. Sell, Market and Operate are in beta, and publishing your app to the internet from Imagi is not available yet. We are actively developing Imagi, so features may change, be added or be removed at any time.'
      },
      {
        badge: '3. Your Account',
        description: 'Give us accurate information and keep your password safe. You are responsible for everything done through your account. Tell us promptly if you think someone else has accessed it.'
      },
      {
        badge: '4. Your Content and AI Output',
        items: [
          {
            title: '4.1 What You Own',
            text: 'You keep ownership of what you bring to Imagi and, as between you and Imagi, of the code and content the agents create for your projects. You give Imagi permission to store, process and display that content only as needed to run the service for you, including sending it to the providers described in our Privacy Policy.'
          },
          {
            title: '4.2 AI Can Make Mistakes',
            text: 'Imagi\'s agents use AI, and their output can be wrong, incomplete, insecure, or similar to content made for others. Review and test what Imagi produces before you rely on it. You are responsible for your app, how you use it, and making sure it follows the laws that apply to you.'
          },
          {
            title: '4.3 Imagi Is Open Source',
            text: 'Imagi\'s source code is open source under the MIT License, and that license governs your use of the code itself. These terms cover your use of the hosted Imagi service. Prebuilt pieces Imagi adds to your project, such as sign-in and payment pages, are yours to use in that project. If you send us feedback, we may use it freely.'
          }
        ]
      },
      {
        badge: '5. Acceptable Use',
        description: 'Do not use Imagi to break the law; to build or host malware, scams, phishing or deceptive apps; to send spam or texts to people who have not agreed to receive them; to infringe anyone\'s rights; to harass or harm others; to attack, overload or get around the limits of Imagi or its providers; or to access other users\' accounts or data. You must also follow the usage policies of the AI providers Imagi relies on. We may remove content or limit accounts that break these rules.'
      },
      {
        badge: '6. Connected Services',
        description: 'Some features work through outside services you connect, such as Stripe for taking payments in Sell, Twilio for texts, and Google Ads or Meta for advertising. Your use of those services is governed by their own terms. You are responsible for any fees they charge, including ad spend on accounts you connect, and for your dealings with your own customers. Imagi is not a party to sales you make.'
      },
      {
        badge: '7. Plans and Payment',
        items: [
          {
            title: '7.1 Plans',
            text: 'Imagi has four plans: Free ($0), Hobby ($10 a month), Pro ($25 a month) and Max ($100 a month). Free lets you build apps with Imagi but does not include deploying them. Each paid plan lets you deploy a set number of apps (up to 3 on Hobby, up to 10 on Pro, and unlimited on Max) and includes compute each month to run them, up to the amount of the plan\'s price. Features may differ between plans.'
          },
          {
            title: '7.2 Paid Plans Are Not Yet Available',
            text: 'Paid plans and deploying from Imagi are not available yet, and nothing is charged today. Nothing will be charged to you unless you choose a paid plan. We will update these terms before paid plans go on sale.'
          },
          {
            title: '7.3 Usage Limits',
            text: 'Plans may include limits on AI usage and compute. When a limit is reached, runs or apps may stop until usage frees up or the next period begins. We may change plans, their prices and their limits, and we will update this page when we do.'
          },
          {
            title: '7.4 Your Own AI Accounts',
            text: 'We plan to let you connect AI accounts you hold with other providers. When you use one through Imagi, that provider\'s terms govern it, and you are responsible for following them and for any fees they charge.'
          }
        ]
      },
      {
        badge: '8. Disclaimers',
        description: 'Imagi is provided "as is" and "as available". To the fullest extent the law allows, we make no warranties of any kind, including that the service will be uninterrupted, error-free or secure, that AI output will be accurate, or that your data will never be lost. Keep your own copies of anything important.'
      },
      {
        badge: '9. Limitation of Liability',
        description: 'To the fullest extent the law allows, Imagi will not be liable for indirect, incidental, special, consequential or punitive damages, or for lost profits, revenue, data or goodwill. Imagi\'s total liability for any claim relating to the service is limited to the greater of what you paid Imagi in the 12 months before the claim, or $100.'
      },
      {
        badge: '10. Indemnity',
        description: 'You agree to cover Imagi\'s losses and costs, including reasonable legal fees, from claims arising out of your content, your app, your use of Imagi, or your breach of these terms.'
      },
      {
        badge: '11. Ending Your Use',
        description: 'You can stop using Imagi and ask us to close your account at any time. We may suspend or close an account that breaks these terms, puts Imagi or others at risk, or goes unpaid. Sections 4 and 8 through 10 continue to apply after your account closes.'
      },
      {
        badge: '12. Changes and Contact',
        description: 'We may update these terms as Imagi changes. When we do, we will change the date at the top of this page, and for significant changes we will let you know in the product or by email. Continuing to use Imagi after a change means you accept the updated terms.'
      }
    ]

    return {
      sections,
      parseBadge,
      sectionNum,
      sectionId
    }
  }
})
</script>

<style scoped>
/* Staggered entrance on load. Stays CSS: a scoped @keyframes name is hashed,
   so a utility can't reference it (and the delays must follow the shorthand). */
.legal-rise {
  animation: legal-rise 0.8s cubic-bezier(0.22, 1, 0.36, 1) both;
}

.legal-rise:nth-child(2) { animation-delay: 60ms; }
.legal-rise:nth-child(3) { animation-delay: 120ms; }
.legal-rise:nth-child(4) { animation-delay: 180ms; }

@keyframes legal-rise {
  from { opacity: 0; transform: translateY(16px); }
  to { opacity: 1; transform: none; }
}

@media (prefers-reduced-motion: reduce) {
  .legal-rise { animation: none; }
}
</style>
