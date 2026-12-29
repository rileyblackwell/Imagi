<!--
  ChoiceSegments.vue — one radio choice in a row, the blended line under the chosen one.

  The workspace settings' control for a short, ordered list: each option's
  name with an optional line under it (ModelChoice puts the tier there).
-->
<template>
  <div
    role="radiogroup"
    :aria-label="label"
    class="switch switch--fill"
  >
    <button
      v-for="o in options"
      :key="o.id"
      type="button"
      role="radio"
      :aria-checked="o.id === modelValue"
      :title="o.title"
      @click="o.id !== modelValue && emit('update:modelValue', o.id)"
    >
      <span class="flex flex-col items-center gap-px py-1.5">
        <span class="choice-segments__name">{{ o.name }}</span>
        <span v-if="o.sub" class="text-[11px] font-medium text-sl-muted">{{ o.sub }}</span>
      </span>
    </button>
  </div>
</template>

<script setup lang="ts">
export interface ChoiceSegment {
  id: string
  name: string
  /** A short line under the name */
  sub?: string
  /** Hover text */
  title?: string
}

defineProps<{
  options: ChoiceSegment[]
  modelValue: string | null
  /** The group's accessible name */
  label: string
}>()

const emit = defineEmits<{ (e: 'update:modelValue', id: string): void }>()
</script>
