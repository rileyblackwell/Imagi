<!--
  Settings, loosely after Claude's: a column of sections on the left and the
  chosen section on the right. Below md the column becomes a row of pills
  that scrolls sideways. The section lives in the address
  (/settings/<section>), so each one can be linked to; /settings is Profile,
  and an unknown section goes back to Profile.
-->
<template>
  <div class="spotlight frame-page settings-page">
  <DefaultLayout>
    <div class="editorial relative min-h-screen">
      <section class="sl-opener !pb-[clamp(20px,3vw,32px)]">
        <div class="sl-spot" aria-hidden="true"></div>
        <div class="sl-wrap flex flex-col items-start gap-[14px]">
          <h1 class="sl-display rise-item m-0 text-[clamp(36px,5vw,56px)] leading-[1.04] tracking-[-0.035em]">Settings</h1>
        </div>
      </section>

      <div class="sl-wrap pb-[clamp(72px,9vw,120px)]">
        <div class="grid gap-8 md:grid-cols-[13rem_minmax(0,1fr)] md:gap-12 lg:grid-cols-[15rem_minmax(0,1fr)]">
          <nav aria-label="Settings" class="settings-nav min-w-0">
            <ul
              class="m-0 p-0 list-none flex gap-2 overflow-x-auto pb-1 -mx-1 px-1 [scrollbar-width:none]
                     md:flex-col md:gap-1 md:overflow-visible md:pb-0 md:mx-0 md:px-0 md:sticky md:top-[calc(3.5rem+24px)]"
            >
              <li v-for="item in sections" :key="item.slug" class="shrink-0">
                <router-link
                  :to="{ name: 'settings', params: { section: item.slug } }"
                  class="settings-nav__link flex items-center whitespace-nowrap rounded-full h-10 px-4 text-[0.9375rem]
                         border [transition:background-color_0.2s_ease,color_0.2s_ease,border-color_0.2s_ease] focus-ring
                         md:rounded-[12px] md:border-transparent"
                  :class="current === item.slug
                    ? 'is-active border-sl-line-strong bg-sl-chip-bg-hover text-sl-text font-semibold md:bg-sl-chip-bg-hover'
                    : 'border-sl-line text-sl-muted font-medium hover:text-sl-text hover:bg-sl-chip-bg'"
                  :aria-current="current === item.slug ? 'page' : undefined"
                >
                  {{ item.label }}
                </router-link>
              </li>
            </ul>
          </nav>

          <div class="min-w-0 max-w-[44rem]">
            <ProfileSection v-if="current === 'profile'" />
            <AppearanceSection v-else-if="current === 'appearance'" />
            <SettingsSection
              v-else-if="current === 'ai-accounts'"
              id="settings-ai-accounts"
              title="AI accounts"
              lede="Imagi builds with your own ChatGPT plan, so you don't pay twice."
            >
              <AiAccountList heading-tag="h3" return-to="/settings/ai-accounts" />
            </SettingsSection>
            <SettingsSection
              v-else-if="current === 'models'"
              id="settings-models"
              title="Models"
              lede="What new coordinators and threads start on, in every project. You can still change one from its own text box."
            >
              <div :class="[card, 'p-6']">
                <DefaultModelsForm />
              </div>
            </SettingsSection>
            <ConnectorsSection v-else-if="current === 'connectors'" />
            <PlanSection v-else-if="current === 'plan'" />
            <SecuritySection v-else-if="current === 'security'" />
          </div>
        </div>
      </div>
    </div>
  </DefaultLayout>
  </div>
</template>

<script setup lang="ts">
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { DefaultLayout } from '@/shared/layouts'
import SettingsSection from '../components/SettingsSection.vue'
import ProfileSection from '../components/ProfileSection.vue'
import AppearanceSection from '../components/AppearanceSection.vue'
import AiAccountList from '../components/AiAccountList.vue'
import ConnectorsSection from '../components/ConnectorsSection.vue'
import PlanSection from '../components/PlanSection.vue'
import SecuritySection from '../components/SecuritySection.vue'
import DefaultModelsForm from '@/apps/imagi/build/components/organisms/workspace/DefaultModelsForm.vue'
import { card } from '../styles'

defineOptions({ name: 'SettingsPage' })

type SettingsSlug = 'profile' | 'appearance' | 'ai-accounts' | 'models' | 'connectors' | 'plan' | 'security'

const sections: { slug: SettingsSlug; label: string }[] = [
  { slug: 'profile', label: 'Profile' },
  { slug: 'appearance', label: 'Appearance' },
  { slug: 'ai-accounts', label: 'AI accounts' },
  { slug: 'models', label: 'Models' },
  { slug: 'connectors', label: 'Connectors' },
  { slug: 'plan', label: 'Plan and usage' },
  { slug: 'security', label: 'Account and security' },
]

const route = useRoute()
const router = useRouter()

const requested = computed(() => {
  const raw = route.params.section
  return (Array.isArray(raw) ? raw[0] : raw) || 'profile'
})

const current = computed<SettingsSlug>(() =>
  sections.some((s) => s.slug === requested.value) ? (requested.value as SettingsSlug) : 'profile',
)

// An unknown section goes back to Profile, in the address too.
watch(
  requested,
  (slug) => {
    if (!sections.some((s) => s.slug === slug)) {
      router.replace({ name: 'settings', params: { section: 'profile' } })
    }
  },
  { immediate: true },
)
</script>
