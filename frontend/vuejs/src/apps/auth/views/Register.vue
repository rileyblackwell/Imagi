<template>
  <div class="grid gap-5">
    <!-- Google first, then the hairline "or", then username and password -->
    <GoogleSignInButton id="register-google" :disabled="authStore.loading || isSubmitting" />
    <AuthDivider />

    <Form v-slot="{ submitCount: formSubmitCount }" class="grid gap-4" @submit="handleSubmit">
      <Field name="username" rules="required|username" :validateOnBlur="false" v-slot="{ errorMessage, field }">
        <div>
          <FormInput
            id="register-username"
            :modelValue="field.value || ''"
            @update:modelValue="field.onChange"
            @blur="field.onBlur"
            name="username"
            label="Username"
            icon="fas fa-user"
            autocomplete="username"
            placeholder="Create a username (min. 3 characters)"
            :disabled="authStore.loading || isSubmitting"
            :hasError="!!errorMessage && formSubmitCount> 0"
          />
          <transition v-bind="fadeUp">
            <p v-if="errorMessage && formSubmitCount> 0" aria-live="polite" class="af-error">{{ errorMessage }}</p>
          </transition>
        </div>
      </Field>

      <Field name="email" rules="required|email" :validateOnBlur="false" v-slot="{ errorMessage, field }">
        <div>
          <FormInput
            id="register-email"
            :modelValue="field.value || ''"
            @update:modelValue="field.onChange"
            @blur="field.onBlur"
            name="email"
            label="Email"
            icon="fas fa-envelope"
            autocomplete="email"
            placeholder="Enter your email address"
            :disabled="authStore.loading || isSubmitting"
            :hasError="!!errorMessage && formSubmitCount> 0"
          />
          <transition v-bind="fadeUp">
            <p v-if="errorMessage && formSubmitCount> 0" aria-live="polite" class="af-error">{{ errorMessage }}</p>
          </transition>
        </div>
      </Field>

      <Field name="password" rules="required|registration_password" :validateOnBlur="false" v-slot="{ errorMessage, field, value }">
        <div>
          <PasswordInput
            id="register-password"
            :modelValue="field.value || ''"
            @update:modelValue="field.onChange"
            @blur="field.onBlur"
            name="password"
            label="Password"
            autocomplete="new-password"
            placeholder="Create password"
            :disabled="authStore.loading || isSubmitting"
            :hasError="!!errorMessage && formSubmitCount> 0"
          />
          <!-- The requirements tick off on an inset tile as you type -->
          <div class="auth-tile mt-3">
            <PasswordRequirements
              :password="value || ''"
              ref="passwordRequirements"
            />
          </div>
        </div>
      </Field>

      <Field name="password_confirmation" rules="required|password_confirmation:@password" :validateOnBlur="false" v-slot="{ errorMessage, field }">
        <div>
          <PasswordInput
            id="register-password-confirm"
            :modelValue="field.value || ''"
            @update:modelValue="field.onChange"
            @blur="field.onBlur"
            name="password_confirmation"
            label="Confirm password"
            autocomplete="new-password"
            placeholder="Confirm password"
            :disabled="authStore.loading || isSubmitting"
            :hasError="!!errorMessage && formSubmitCount> 0"
          />
          <transition v-bind="fadeUp">
            <p v-if="errorMessage && formSubmitCount> 0" aria-live="polite" class="af-error">{{ errorMessage }}</p>
          </transition>
        </div>
      </Field>

      <!-- Terms on an inset tile, the server's message, then the ink submit pill -->
      <div class="grid gap-4 pt-1">
        <div class="auth-tile">
          <Field name="agreeToTerms" :rules="{ required: { allowFalse: false } }" :validateOnBlur="false" v-slot="{ errorMessage }">
            <FormCheckbox
              name="agreeToTerms"
              :disabled="authStore.loading || isSubmitting"
            >
              I agree to the
              <router-link to="/terms" class="af-link">
                Terms of Service
              </router-link>
              and
              <router-link to="/privacy" class="af-link">
                Privacy Policy
              </router-link>
            </FormCheckbox>
            <p v-if="(errorMessage || !hasAcceptedTerms) && formSubmitCount> 0" aria-live="polite" class="af-error ml-7">You must accept the terms to continue</p>
          </Field>
        </div>

        <transition v-bind="fadeUp">
          <div v-if="serverError" role="alert" class="af-alert">
            <p class="m-0">{{ serverError }}</p>
          </div>
        </transition>

        <button
          id="register-submit"
          type="submit"
          :disabled="authStore.loading || isSubmitting"
          :aria-busy="authStore.loading || isSubmitting || undefined"
          class="btn w-full"
        >
          {{ authStore.loading || isSubmitting ? 'Creating account...' : 'Create Account' }}
        </button>
      </div>
    </Form>

    <!-- The way to sign in, on the card's foot row -->
    <div class="auth-foot">
      <AuthLinks />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { Form, Field } from 'vee-validate'
import { useRegisterForm } from '@/apps/auth/composables/useRegisterForm'
import type { PasswordRequirementsRef } from '@/apps/auth/types/form'

import {
  GoogleSignInButton,
  AuthDivider,
  AuthLinks,
  PasswordInput,
  FormInput,
  FormCheckbox,
  PasswordRequirements,
} from '@/apps/auth/components'

const { authStore, serverError, isSubmitting, hasAcceptedTerms, onSubmit: handleSubmit } = useRegisterForm()
const passwordRequirements = ref<PasswordRequirementsRef | null>(null)

defineOptions({
  name: 'Register'
})
// Error messages fade up into place. `!` so the enter/leave transition wins
// over any transition the message carries on its own.
const fadeUp = {
  enterActiveClass: '![transition:all_0.4s_cubic-bezier(0.4,0,0.2,1)] motion-reduce:![transition:none]',
  leaveActiveClass: '![transition:all_0.4s_cubic-bezier(0.4,0,0.2,1)] motion-reduce:![transition:none]',
  enterFromClass: 'opacity-0 translate-y-[10px] motion-reduce:transform-none',
  leaveToClass: 'opacity-0 translate-y-[10px] motion-reduce:transform-none',
}
</script>
