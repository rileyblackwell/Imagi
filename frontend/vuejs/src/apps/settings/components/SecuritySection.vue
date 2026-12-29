<!-- Settings > Account and security: change your password, and the Google
     sign-in row. Google sign-in isn't set up yet, so the row says so and its
     button stays off. -->
<template>
  <SettingsSection id="settings-security" title="Account and security" lede="Your password and the ways you can sign in.">
    <PasswordForm />

    <div :class="[card, 'mt-6 p-6 flex flex-wrap items-center justify-between gap-4']" class="google-row">
      <div>
        <p class="m-0 text-[0.9375rem] font-semibold text-sl-text">Google sign-in</p>
        <p class="mt-1" :class="note">
          Not set up yet. Use your username and password for now.
        </p>
      </div>
      <button id="settings-google-link" type="button" class="btn btn--quiet btn--sm" disabled aria-disabled="true">
        Not set up yet
      </button>
    </div>
  </SettingsSection>
</template>

<script setup lang="ts">
import SettingsSection from './SettingsSection.vue'
import PasswordForm from './PasswordForm.vue'
import { card, note } from '../styles'
</script>
