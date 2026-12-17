<!--
  EffortChoice.vue — Low to Max, as one segmented choice.

  The workspace settings' effort control: the ladder faster → smarter, each
  rung's one-line description on hover.
-->
<template>
  <ChoiceSegments
    :options="efforts"
    :model-value="modelValue"
    :label="label"
    @update:model-value="id => emit('update:modelValue', id as ReasoningEffort)"
  />
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { reasoningEffortsForModel, type ReasoningEffort } from '../../../types/services'
import ChoiceSegments from './ChoiceSegments.vue'

const props = defineProps<{
  modelValue: ReasoningEffort | null
  /** The group's accessible name */
  label: string
  /** The model it is for: an OpenAI model's ladder stops at Extra High. */
  modelId?: string | null
}>()

const emit = defineEmits<{ (e: 'update:modelValue', id: ReasoningEffort): void }>()

const efforts = computed(() =>
  reasoningEffortsForModel(props.modelId).map(e => ({ id: e.id, name: e.name, title: e.description }))
)
</script>
