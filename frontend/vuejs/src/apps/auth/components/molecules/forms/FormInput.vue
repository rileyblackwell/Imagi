<template>
  <div class="form-group">
    <label class="block" :for="inputId">
      <span class="af-label">{{ label }}</span>
      <!-- A hairline field with an ink focus ring (.af-input in
           apps/auth/styles/auth-frame.css). An error turns the hairline red;
           the message itself sits under the field. `icon` is still accepted
           but no longer drawn: Frame fields carry no decorative icons. -->
      <input
        :id="inputId"
        :value="modelValue"
        @input="$emit('update:modelValue', $event.target.value)"
        @blur="$emit('blur', $event)"
        @change="$emit('change', $event)"
        :name="name"
        :type="inputType"
        :autocomplete="autocomplete"
        :disabled="disabled"
        :placeholder="placeholder"
        :aria-invalid="hasError ? 'true' : undefined"
        class="af-input"
      >
    </label>
    <ErrorMessage v-if="showError" :name="name" class="af-error">
      <i class="fas fa-exclamation-circle mt-1.5 text-[11px] text-sl-bad" aria-hidden="true"></i>
    </ErrorMessage>
  </div>
</template>

<script setup>
import { ErrorMessage } from 'vee-validate'
import { computed } from 'vue'
import '@/apps/auth/styles/auth-frame.css'

const props = defineProps({
  id: {
    type: String,
    default: ''
  },
  modelValue: {
    type: String,
    default: ''
  },
  name: {
    type: String,
    required: true
  },
  label: {
    type: String,
    required: true
  },
  type: {
    type: String,
    default: 'text'
  },
  icon: {
    type: String,
    required: true
  },
  disabled: {
    type: Boolean,
    default: false
  },
  placeholder: {
    type: String,
    default: ''
  },
  autocomplete: {
    type: String,
    default: 'off'
  },
  showError: {
    type: Boolean,
    default: true
  },
  hasError: {
    type: Boolean,
    default: false
  }
})

defineEmits(['update:modelValue', 'blur', 'change'])

const inputId = computed(() => props.id || `field-${props.name}`)

const inputType = computed(() => {
  return props.type
})
</script>

<style scoped>
/* Stays CSS: autofill is a browser state with its own background. The inset
   paints the field in the card's colour (Frame: white in light, #1b1b1f in
   dark) so a filled-in field does not turn yellow. */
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
