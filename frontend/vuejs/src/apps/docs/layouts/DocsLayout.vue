<!--
  The docs shell, in the Frame look (shared/styles/frame.css, .frame-page),
  with the docs' own reading styles in ../styles/docs-frame.css.
-->
<template>
  <DashboardLayout
    storageKey="docs_sidebar_collapsed"
    class="spotlight frame-page docs-frame"
    aside-width-class="w-64"
    content-offset-class="md:ml-64"
    mobile-default-collapsed
    site-nav
  >
    <!-- Section header: a quiet sentence-case title, aligned with the links -->
    <template #sidebar-header>
      <div class="pl-3">
        <span class="docs-nav__title">Documentation</span>
      </div>
    </template>

    <template #sidebar-content="{ setSidebarCollapsed }">
      <nav aria-label="Documentation" class="px-3 pt-3 pb-6 space-y-0.5">
        <!-- Quiet links; the current page reads in the text colour -->
        <router-link
          v-for="item in navigationItems"
          :key="item.to"
          :to="item.to"
          :aria-current="isActive(item.to) ? 'page' : undefined"
          class="docs-nav__link"
          @click="closeMobileSidebar(setSidebarCollapsed)"
        >
          <span class="truncate">{{ item.name }}</span>
        </router-link>
      </nav>
    </template>

    <!-- The page floor -->
    <div class="fixed inset-0 pointer-events-none z-0 bg-sl-bg" aria-hidden="true"></div>

    <div class="min-h-screen relative">
      <div class="docs-content relative z-10 px-6 pt-10 pb-20 md:px-8 md:pt-12 lg:px-12 lg:pt-16 lg:pb-28">
        <slot></slot>
      </div>
    </div>
  </DashboardLayout>
</template>

<script setup>
import { useRoute } from 'vue-router'
import { DashboardLayout } from '@/shared/layouts'
import '../styles/docs-frame.css'

const route = useRoute()

const navigationItems = [
  { name: 'Welcome', to: '/docs' },
  { name: 'Building with AI', to: '/docs/building' },
  { name: 'Models & Reasoning', to: '/docs/models' },
  { name: 'Plans & Usage', to: '/docs/plans' }
]

const isActive = (path) => route.path === path

const closeMobileSidebar = (setSidebarCollapsed) => {
  if (typeof window !== 'undefined' && window.innerWidth < 768) {
    setSidebarCollapsed(true)
  }
}
</script>

<style scoped>
/* Links in the docs pages (slot content) are never underlined, even over a
   link's own hover:underline; this rule's weight (0-2-1) is what wins that. */
.docs-content :deep(a) {
  text-decoration: none;
}
</style>
