<!-- The site footer, kept short. On top, the nav bar's logo on its own and
     the Product, Company and Legal groups, each name in ink with its links in
     grey right under it. A thin bottom line carries what Imagi is and the
     copyright, with a small theme switch in the bottom right corner.

     It renders outside every page's .frame root, so it is its own: that
     brings the --sl-* tokens and the page floor (--sl-bg) in both themes. -->
<template>
  <footer class="frame sf-footer border-t border-t-sl-line">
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

      <!-- Bottom line: what Imagi is on the left, then the copyright, with the
           theme switch in the right corner on the copyright's own line. On a
           phone the first sentence sits above that line, and takes the licence
           with it so the two always fit side by side. The switch is pulled out
           by its own padding, so its last word ends on the page's edge. -->
      <div class="flex flex-col gap-y-1 py-4 border-t border-t-sl-line min-[760px]:flex-row min-[760px]:items-center min-[760px]:justify-between min-[760px]:gap-x-6">
        <p class="m-0 text-[13px] text-sl-muted">
          Imagi is the easiest way to build and deploy apps.
          <span class="whitespace-nowrap min-[760px]:hidden">MIT licensed.</span>
        </p>
        <div class="flex items-center justify-between gap-x-3 min-[760px]:gap-x-5">
          <p class="m-0 text-[13px] text-sl-muted whitespace-nowrap">
            &copy; {{ currentYear }} Imagi.
            <span class="max-[759.98px]:hidden">MIT licensed.</span>
          </p>
          <ThemeToggle class="-mr-3" />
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
