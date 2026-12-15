<!-- The site footer, kept short and laid out across the width: the wordmark
     and one line on the left, the Product, Company and Legal groups on the
     right with each group's links in a row, and a thin bottom line with the
     copyright, the licence and the theme switch.

     It renders outside every page's .spotlight root, so it is its own: that
     brings the --sl-* tokens and the page floor (--sl-bg) in both themes.
     `.site-frame` (shared/styles/site-frame.css) sets them to the homepage's
     Frame look on every page: white or near-black, Instrument Sans, ink links
     and grey labels in sentence case. -->
<template>
  <footer class="spotlight site-frame border-t border-t-sl-line">
    <div class="max-w-7xl mx-auto px-6 sm:px-8 lg:px-12">
      <!-- One band laid out across the width: the wordmark and its line on the
           left, and each group on the right as a single row (its name, then
           its links side by side), so nothing stacks into tall columns -->
      <div class="flex flex-wrap items-center justify-between gap-x-10 gap-y-4 py-6">
        <div class="flex flex-wrap items-baseline gap-x-4 gap-y-1">
          <ImagiLogo size="md" />
          <p class="m-0 text-[14px] leading-[1.5] text-sl-muted">Imagi is the open source way to build and deploy apps.</p>
        </div>

        <nav class="flex flex-wrap items-baseline gap-x-8 gap-y-2" aria-label="Footer">
          <div v-for="col in columns" :key="col.title" class="flex items-baseline gap-x-3">
            <h2 class="m-0 text-[13.5px] font-normal text-sl-muted">{{ col.title }}</h2>
            <ul class="m-0 p-0 list-none flex flex-wrap items-baseline gap-x-4 gap-y-1">
              <li v-for="link in col.links" :key="link.label">
                <router-link :to="link.to" :class="linkClass">{{ link.label }}</router-link>
              </li>
            </ul>
          </div>
        </nav>
      </div>

      <div class="flex flex-wrap items-center justify-between gap-y-2 gap-x-6 py-3 border-t border-t-sl-line">
        <p class="m-0 text-[13px] text-sl-muted">&copy; {{ currentYear }} Imagi. MIT licensed.</p>
        <ThemeToggle />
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
  'text-[14px] text-sl-text rounded-[2px] [transition:color_0.2s_cubic-bezier(0.22,1,0.36,1)] hover:text-sl-muted'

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
