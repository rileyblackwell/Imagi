<!-- Auth layout in the Frame look (shared/styles/frame.css):
     the form in one card on the plain page, with the lit lower edge
     (shared/styles/lit-edge.css). The card opens on the logo, the headline and
     one short line, all centred. The card's own rules live in
     apps/auth/styles/auth-frame.css. -->
<template>
  <div class="frame auth-frame auth-root">
  <DefaultLayout minimal-nav>
    <div class="auth-stage">
      <div class="auth-panel lit-box auth-rise">
        <div class="auth-head">
          <!-- ImagiLogo's root is a block, so it needs an inline-flex wrapper -->
          <span class="inline-flex"><ImagiLogo size="lg" to="/" /></span>

          <h1 class="auth-title">
            {{ route.meta.title }}
          </h1>
          <p class="auth-sub">
            {{ route.meta.subtitle }}
          </p>
        </div>

        <router-view v-slot="{ Component }">
          <transition
            mode="out-in"
            enter-active-class="[transition:opacity_0.2s_ease]"
            leave-active-class="[transition:opacity_0.2s_ease]"
            enter-from-class="opacity-0"
            leave-to-class="opacity-0"
          >
            <component :is="Component" />
          </transition>
        </router-view>
      </div>
    </div>
  </DefaultLayout>
  </div>
</template>

<script setup lang="ts">
import DefaultLayout from '@/shared/layouts/DefaultLayout.vue'
import { useRoute } from 'vue-router'
import { ImagiLogo } from '@/shared/components/molecules'
import '@/apps/auth/styles/auth-frame.css'

const route = useRoute()
</script>
