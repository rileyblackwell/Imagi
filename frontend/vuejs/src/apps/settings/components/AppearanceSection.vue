<!-- Settings > Appearance: the same System / Light / Dark switch the footer
     carries, reading and writing the theme store. -->
<template>
  <SettingsSection id="settings-appearance" title="Appearance" lede="Choose how Imagi looks on this device.">
    <div :class="[card, 'p-6 flex flex-wrap items-center justify-between gap-4']">
      <div>
        <p class="m-0 text-[0.9375rem] font-semibold text-sl-text">Theme</p>
        <p class="mt-1" :class="note">System follows your device's setting.</p>
      </div>
      <ThemeToggle id-prefix="settings-theme" label="Theme" />
    </div>
  </SettingsSection>
</template>

<script setup lang="ts">
import { ThemeToggle } from '@/shared/components/atoms'
import SettingsSection from './SettingsSection.vue'
import { card, note } from '../styles'
</script>
