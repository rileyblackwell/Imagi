<!-- The site footer, kept short. On top, the nav bar's logo on its own and
     the Product, Company and Legal groups, each name in ink with its links in
     grey right under it. A thin bottom line carries what Imagi is on the left,
     and the copyright and a small theme switch on the right.

     It renders outside every page's .spotlight root, so it is its own: that
     brings the --sl-* tokens and the page floor (--sl-bg) in both themes.
     `.site-frame` (shared/styles/site-frame.css) sets them to the homepage's
     Frame look on every page. -->
<template>
  <footer class="spotlight site-frame sf-footer border-t border-t-sl-line">
    <div class="max-w-7xl mx-auto px-6 sm:px-8 lg:px-12">
      <!-- Top: the same logo as the nav bar on its own, and the three groups,
           each name in ink with its links in grey right under it -->
      <div class="flex flex-col gap-8 pt-10 pb-9 min-[760px]:flex-row min-[760px]:items-start min-[760px]:justify-between">
        <ImagiLogo size="md" />

        <nav class="grid grid-cols-3 gap-x-8 sm:gap-x-16" aria-label="Footer">
          <div v-for="col in columns" :key="col.title">
            <h2 class="m-0 mb-3 text-[13.5px] font-medium text-sl-text">{{ col.title }}</h2>
            <ul class="m-0 p-0 list-none grid gap-2">
              <li v-for="link in col.links" :key="link.label">
                <router-link :to="link.to" :class="linkClass">{{ link.label }}</router-link>
              </li>
            </ul>
          </div>
        </nav>
      </div>

      <!-- Bottom line: what Imagi is on the left; the copyright and the theme
           switch on the right -->
      <div class="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 py-4 border-t border-t-sl-line">
        <p class="m-0 text-[13px] text-sl-muted">Imagi is the open source way to build and deploy apps.</p>
        <div class="flex flex-wrap items-center gap-x-5 gap-y-3">
          <p class="m-0 text-[13px] text-sl-muted">&copy; {{ currentYear }} Imagi. MIT licensed.</p>
          <ThemeToggle />
        </div>
      </div>
    </div>
  </footer>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { ThemeToggle } from '@/shared/components/atoms'
import { ImagiLogo } from '@/shared/components/molecules'

const currentYear = computed(() => new Date().getFullYear())

const linkClass =
  'text-[14px] text-sl-muted rounded-[2px] [transition:color_0.2s_cubic-bezier(0.22,1,0.36,1)] hover:text-sl-text'

const columns: { title: string; links: { label: string; to: string }[] }[] = [
  {
    title: 'Product',
    links: [
      { label: 'Pricing', to: '/payments/pricing' },
      { label: 'Docs', to: '/docs' },
    ],
  },
  {
    title: 'Company',
    links: [
      { label: 'About', to: '/about' },
    ],
  },
  {
    title: 'Legal',
    links: [
      { label: 'Privacy Policy', to: '/privacy' },
      { label: 'Terms of Service', to: '/terms' },
    ],
  },
]
</script>
