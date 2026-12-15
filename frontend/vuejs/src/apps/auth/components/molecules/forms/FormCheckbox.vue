<!-- A checkbox with its sentence beside it. The box takes the text colour
     (ink in light, white in dark) and the sentence reads muted. -->
<template>
  <div class="flex items-start">
    <div class="flex items-center h-5">
      <Field
        :name="name"
        type="checkbox"
        :value="true"
        v-slot="{ field }"
      >
        <input
          type="checkbox"
          v-bind="field"
          :disabled="disabled"
          class="w-4 h-4 m-0 rounded cursor-pointer
                 accent-[color:var(--sl-text)]
                 disabled:opacity-50 disabled:cursor-not-allowed"
          :class="controlFocus"
        >
      </Field>
    </div>
    <div class="ml-3">
      <label class="text-[13.5px] leading-[1.5] text-sl-muted">
        <slot></slot>
      </label>
    </div>
  </div>
</template>

<script setup>
import { Field } from 'vee-validate'
import { controlFocus } from '@/shared/styles/forms'

defineProps({
  name: {
    type: String,
    required: true
  },
  disabled: {
    type: Boolean,
    default: false
  }
})
</script>
