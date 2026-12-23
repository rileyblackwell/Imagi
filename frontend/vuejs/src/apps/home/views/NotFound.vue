<!--
  Not found: any address no route matches.

  The same lit opener as pricing and the legal pages, saying plainly that the
  page isn't here and offering the two ways on: home (the lit button) and the
  docs (outline). Signed-in visitors get their projects instead of home, since
  that is where they were most likely headed.
-->
<template>
  <div class="spotlight frame-page not-found-page">
  <DefaultLayout>
    <div class="editorial relative">
      <section class="sl-opener min-h-[70vh] !pb-[clamp(72px,9vw,120px)]">
        <div class="sl-spot" aria-hidden="true"></div>
        <div class="sl-dots" aria-hidden="true"></div>
        <div class="sl-wrap sl-opener__inner">
          <p class="sl-eyebrow sl-pill nf-rise">
            <span class="sl-pip" aria-hidden="true"></span>
            <span>404</span>
          </p>
          <h1 class="sl-display sl-h1 nf-rise !text-[clamp(44px,7.4vw,96px)]">
            This page isn't here
          </h1>
          <p class="sl-lede nf-rise">
            The address may be mistyped, or the page may have moved.
          </p>
          <div class="nf-rise mt-[clamp(20px,3vw,32px)] flex flex-wrap items-center justify-center gap-3">
            <router-link id="not-found-primary" :to="primary.to" class="btn-primary group">
              <span>{{ primary.label }}</span>
              <svg class="w-4 h-4 ml-1 transition-transform duration-300 group-hover:translate-x-1 motion-reduce:transition-none" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 8l4 4m0 0l-4 4m4-4H3" />
              </svg>
            </router-link>
            <router-link id="not-found-docs" to="/docs" class="btn-outline">Read the docs</router-link>
          </div>
        </div>
      </section>
    </div>
  </DefaultLayout>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { DefaultLayout } from '@/shared/layouts'
import { useAuthStore } from '@/shared/stores/auth'

const auth = useAuthStore()

const primary = computed(() =>
  auth.isAuthenticated
    ? { to: '/imagi/projects', label: 'Go to your projects' }
    : { to: '/', label: 'Go home' },
)
</script>

<style scoped>
/* The opener's staggered rise, as on pricing and legal. */
.nf-rise {
  animation: nf-rise 0.8s cubic-bezier(0.22, 1, 0.36, 1) both;
}
.nf-rise:nth-child(2) { animation-delay: 60ms; }
.nf-rise:nth-child(3) { animation-delay: 120ms; }
.nf-rise:nth-child(4) { animation-delay: 180ms; }

@keyframes nf-rise {
  from { opacity: 0; transform: translateY(16px); }
  to { opacity: 1; transform: none; }
}

@media (prefers-reduced-motion: reduce) {
  .nf-rise { animation: none; }
}
</style>
