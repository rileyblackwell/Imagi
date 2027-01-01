<!--
  RunNeeds.vue — the create page's How should it run step: the app's
  non-functional requirements, for people who have never heard the term.

  Three questions (how many people, how quickly it updates, when it's busy),
  each a Switch that starts on "Not sure". The questions and what each answer tells the build live in
  utils/projectBrief.ts (RUN_QUESTIONS, composeRunNeeds).
-->
<template>
  <div class="run-needs grid gap-[1.1rem]" @focusin="$emit('focus')" @focusout="$emit('blur')">
    <div v-for="question in RUN_QUESTIONS" :key="question.id" class="grid gap-[0.35rem]">
      <p :id="`run-${question.id}`" :class="LABEL">{{ question.label }}</p>
      <div class="switch flex-wrap" role="radiogroup" :aria-labelledby="`run-${question.id}`">
        <button
          v-for="(option, i) in optionsFor(question)"
          :key="option.id"
          type="button"
          role="radio"
          :aria-checked="modelValue[question.id] === option.id"
          :tabindex="modelValue[question.id] === option.id ? 0 : -1"
          :disabled="disabled"
          @click="set(question.id, option.id)"
          @keydown="onKey($event, question, i)"
        >{{ option.label }}</button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { NOT_SURE, RUN_QUESTIONS, type RunNeeds, type RunQuestion } from '../../../utils/projectBrief'

const props = defineProps<{ modelValue: RunNeeds; disabled?: boolean }>()
const emit = defineEmits<{
  (e: 'update:modelValue', value: RunNeeds): void
  (e: 'focus'): void
  (e: 'blur'): void
}>()

const LABEL = 'm-0 text-[13px] font-semibold text-sl-text'

const optionsFor = (question: RunQuestion) => [{ id: NOT_SURE, label: 'Not sure' }, ...question.options]

const set = (key: keyof RunNeeds, value: string) =>
  emit('update:modelValue', { ...props.modelValue, [key]: value })

// A radio group is one Tab stop; the arrow keys move and choose within it.
const STEPS: Record<string, number> = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }
const onKey = (event: KeyboardEvent, question: RunQuestion, index: number) => {
  const step = STEPS[event.key]
  if (!step) return
  event.preventDefault()
  const options = optionsFor(question)
  const next = (index + step + options.length) % options.length
  set(question.id, options[next]!.id)
  const group = (event.currentTarget as HTMLElement).parentElement
  group?.querySelectorAll<HTMLButtonElement>('[role="radio"]')[next]?.focus()
}
</script>
