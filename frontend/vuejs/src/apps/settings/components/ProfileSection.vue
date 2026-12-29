<!-- Settings > Profile: username and email, saved with PATCH /v1/auth/user/.
     The server's own messages show under the field they belong to. -->
<template>
  <SettingsSection id="settings-profile" title="Profile" lede="How you sign in, and where we can reach you.">
    <form :class="[card, 'p-6 grid gap-5']" novalidate @submit.prevent="save">
      <div>
        <label for="settings-username" :class="label">Username</label>
        <input
          id="settings-username"
          v-model.trim="username"
          type="text"
          autocomplete="username"
          :class="[input, errors.username ? inputBad : inputOk]"
          :aria-invalid="errors.username ? 'true' : undefined"
          :aria-describedby="errors.username ? 'settings-username-error' : undefined"
          :disabled="saving"
        />
        <p v-if="errors.username" id="settings-username-error" :class="fieldError">{{ errors.username }}</p>
      </div>

      <div>
        <label for="settings-email" :class="label">Email</label>
        <input
          id="settings-email"
          v-model.trim="email"
          type="email"
          autocomplete="email"
          :class="[input, errors.email ? inputBad : inputOk]"
          :aria-invalid="errors.email ? 'true' : undefined"
          :aria-describedby="errors.email ? 'settings-email-error' : undefined"
          :disabled="saving"
        />
        <p v-if="errors.email" id="settings-email-error" :class="fieldError">{{ errors.email }}</p>
      </div>

      <div class="flex flex-wrap items-center gap-4">
        <button id="settings-profile-save" type="submit" class="btn btn--second" :disabled="saving || !changed" :aria-busy="saving || undefined">
          {{ saving ? 'Saving…' : 'Save changes' }}
        </button>
        <p v-if="status" role="status" :class="status.ok ? note : fieldError" class="!m-0">{{ status.text }}</p>
      </div>
    </form>
  </SettingsSection>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch } from 'vue'
import { useAuthStore } from '@/shared/stores/auth'
import SettingsSection from './SettingsSection.vue'
import { SettingsAPI, errorMessage, fieldErrors, type ProfileChange } from '../services/api'
import { card, label, input, inputOk, inputBad, fieldError, note } from '../styles'

const auth = useAuthStore()

const username = ref(auth.user?.username ?? '')
const email = ref(auth.user?.email ?? '')
const saving = ref(false)
const errors = reactive<Record<string, string>>({})
const status = ref<{ ok: boolean; text: string } | null>(null)

// The store may fill in after the page opens (a refreshed session).
watch(() => auth.user, (user) => {
  if (!saving.value && user) {
    username.value = user.username ?? ''
    email.value = user.email ?? ''
  }
})

const changed = computed(() =>
  username.value !== (auth.user?.username ?? '') || email.value !== (auth.user?.email ?? ''),
)

function clearErrors() {
  for (const key of Object.keys(errors)) delete errors[key]
}

async function save() {
  clearErrors()
  status.value = null
  if (!username.value) errors.username = 'Enter a username.'
  if (!email.value || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value)) errors.email = 'Enter a valid email address.'
  if (Object.keys(errors).length) return

  const payload: ProfileChange = {}
  if (username.value !== auth.user?.username) payload.username = username.value
  if (email.value !== auth.user?.email) payload.email = email.value

  saving.value = true
  try {
    const updated = await SettingsAPI.updateProfile(payload)
    const merged = { ...(auth.user ?? {}), ...(updated ?? {}) } as NonNullable<typeof auth.user>
    auth.user = merged
    localStorage.setItem('user', JSON.stringify(merged))
    username.value = merged.username ?? username.value
    email.value = merged.email ?? email.value
    status.value = { ok: true, text: 'Saved.' }
  } catch (error) {
    Object.assign(errors, fieldErrors(error))
    if (!errors.username && !errors.email) {
      status.value = { ok: false, text: errorMessage(error, "We couldn't save your changes. Try again.") }
    }
  } finally {
    saving.value = false
  }
}
</script>
