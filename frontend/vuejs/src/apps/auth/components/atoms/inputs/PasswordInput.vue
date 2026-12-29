<template>
  <div>
    <label v-if="label" :for="id" class="af-label">{{ label }}</label>
    <div class="relative">
      <!-- A hairline field with an ink focus ring (.af-input in
           apps/auth/styles/auth-frame.css). An error turns the hairline red;
           the message itself sits under the field. -->
      <input
        :id="id"
        :value="modelValue"
        @input="$emit('update:modelValue', $event.target.value)"
        @blur="$emit('blur', $event)"
        @change="$emit('change', $event)"
        :type="inputType"
        :name="name"
        :autocomplete="autocomplete"
        :placeholder="placeholder"
        :required="required"
        :disabled="disabled"
        :aria-invalid="hasError ? 'true' : undefined"
        class="af-input af-input--toggle"
      >
      <button
        type="button"
        @click="togglePassword"
        :aria-label="isVisible ? 'Hide password' : 'Show password'"
        class="btn btn--icon btn--sm absolute right-1.5 top-1/2 -translate-y-1/2"
      >
        <i :class="['fas', isVisible ? 'fa-eye-slash' : 'fa-eye']" aria-hidden="true"></i>
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import '@/apps/auth/styles/auth-frame.css'

const isVisible = ref(false)

const togglePassword = () => {
  isVisible.value = !isVisible.value
}

const inputType = computed(() => isVisible.value ? 'text' : 'password')

defineProps({
  modelValue: {
    type: String,
    default: ''
  },
  label: {
    type: String,
    default: ''
  },
  placeholder: {
    type: String,
    default: ''
  },
  autocomplete: {
    type: String,
    default: 'current-password'
  },
  required: {
    type: Boolean,
    default: false
  },
  disabled: {
    type: Boolean,
    default: false
  },
  id: {
    type: String,
    default: () => `password-input-${Math.random().toString(36).slice(2, 11)}`
  },
  hasError: {
    type: Boolean,
    default: false
  },
  name: {
    type: String,
    default: 'password'
  }
})

defineEmits(['update:modelValue', 'blur', 'change'])
</script>

<style scoped>
/* Stays CSS: autofill is a browser state with its own background. The inset
   paints the field in the card's colour (Frame: white in light, #1b1b1f in
   dark) so a filled-in password does not turn yellow. */
input:-webkit-autofill,
input:-webkit-autofill:hover {
  -webkit-text-fill-color: #141414;
  -webkit-box-shadow: 0 0 0 1000px #ffffff inset;
  transition: background-color 5000s ease-in-out 0s;
}

/* The fill is a box-shadow too, so the focus ring goes on after it */
input:-webkit-autofill:focus {
  -webkit-text-fill-color: #141414;
  -webkit-box-shadow: 0 0 0 1000px #ffffff inset, 0 0 0 1px var(--sl-text),
    0 0 0 4px color-mix(in srgb, var(--sl-text) 9%, transparent);
  transition: background-color 5000s ease-in-out 0s;
}

:root.dark input:-webkit-autofill,
:root.dark input:-webkit-autofill:hover {
  -webkit-text-fill-color: #f1f1f2;
  -webkit-box-shadow: 0 0 0 1000px #1b1b1f inset;
}

:root.dark input:-webkit-autofill:focus {
  -webkit-text-fill-color: #f1f1f2;
  -webkit-box-shadow: 0 0 0 1000px #1b1b1f inset, 0 0 0 1px var(--sl-text),
    0 0 0 4px color-mix(in srgb, var(--sl-text) 9%, transparent);
}
</style>
