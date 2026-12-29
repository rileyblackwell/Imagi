<!-- Change password: current, new and confirm, sent to POST
     /v1/auth/password/. The new password's requirements tick off as you
     type, as on the register page; the server's messages show under the
     field they belong to. -->
<template>
  <form :class="[card, 'p-6 grid gap-5']" novalidate @submit.prevent="submit">
    <h3 class="m-0 font-sl text-[1.125rem] font-bold tracking-[-0.01em] text-sl-text">Change password</h3>

    <div>
      <label for="password-current" :class="label">Current password</label>
      <PasswordInput
        id="password-current"
        v-model="current"
        name="current_password"
        autocomplete="current-password"
        :disabled="saving"
        :has-error="!!errors.current_password"
        :aria-describedby="errors.current_password ? 'password-current-error' : undefined"
      />
      <p v-if="errors.current_password" id="password-current-error" :class="fieldError">{{ errors.current_password }}</p>
    </div>

    <div>
      <label for="password-new" :class="label">New password</label>
      <PasswordInput
        id="password-new"
        v-model="next"
        name="new_password"
        autocomplete="new-password"
        :disabled="saving"
        :has-error="!!errors.new_password"
      />
      <p v-if="errors.new_password" id="password-new-error" :class="fieldError">{{ errors.new_password }}</p>
      <div class="mt-4 p-4 rounded-xl border border-sl-line bg-sl-chip-bg">
        <PasswordRequirements :password="next" class="text-sm" />
      </div>
    </div>

    <div>
      <label for="password-confirm" :class="label">Confirm new password</label>
      <PasswordInput
        id="password-confirm"
        v-model="confirm"
        name="confirm_password"
        autocomplete="new-password"
        :disabled="saving"
        :has-error="!!errors.confirm"
      />
      <p v-if="errors.confirm" id="password-confirm-error" :class="fieldError">{{ errors.confirm }}</p>
    </div>

    <div class="flex flex-wrap items-center gap-4">
      <button id="password-submit" type="submit" class="btn btn--second" :disabled="saving" :aria-busy="saving || undefined">
        {{ saving ? 'Changing…' : 'Change password' }}
      </button>
      <p v-if="status" role="status" class="!m-0" :class="status.ok ? note : fieldError">{{ status.text }}</p>
    </div>
  </form>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { PasswordInput, PasswordRequirements } from '@/apps/auth/components'
import { SettingsAPI, errorMessage, fieldErrors } from '../services/api'
import { card, label, fieldError, note } from '../styles'

const current = ref('')
const next = ref('')
const confirm = ref('')
const saving = ref(false)
const errors = reactive<{ current_password?: string; new_password?: string; confirm?: string }>({})
const status = ref<{ ok: boolean; text: string } | null>(null)

function validate(): boolean {
  errors.current_password = current.value ? undefined : 'Enter your current password.'
  if (!next.value) errors.new_password = 'Enter a new password.'
  else if (next.value.length < 8) errors.new_password = 'Use at least 8 characters.'
  else errors.new_password = undefined
  errors.confirm = confirm.value === next.value ? undefined : "The new passwords don't match."
  return !errors.current_password && !errors.new_password && !errors.confirm
}

async function submit() {
  status.value = null
  if (!validate()) return
  saving.value = true
  try {
    const message = await SettingsAPI.changePassword({
      current_password: current.value,
      new_password: next.value,
    })
    current.value = ''
    next.value = ''
    confirm.value = ''
    status.value = { ok: true, text: message }
  } catch (error) {
    const fields = fieldErrors(error)
    errors.current_password = fields.current_password
    errors.new_password = fields.new_password
    if (!fields.current_password && !fields.new_password) {
      status.value = { ok: false, text: errorMessage(error, "We couldn't change your password. Try again.") }
    }
  } finally {
    saving.value = false
  }
}
</script>
