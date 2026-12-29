<!--
  QuestionChoices.vue — the one-tap answers (and sketch) on an agent's question.

  When the coordinator or a thread asks the user something with ask_user, it
  can offer a few short answers and a small SVG sketch of what it means. The
  sketch is model-written markup, so it is sanitized to plain SVG shapes and
  text before it is drawn. Typing an answer instead always still works; the
  choices are a shortcut, not the only way.
-->
<template>
  <div class="flex flex-col gap-3">
    <!-- eslint-disable-next-line vue/no-v-html -- sanitized to SVG shapes only -->
    <div
      v-if="safeVisual"
      class="question-visual overflow-hidden rounded-[20px] border border-[color:var(--fm-panel-line)] bg-[color:var(--fm-panel-tint)] p-3 text-sl-text
        [&_svg]:block [&_svg]:h-auto [&_svg]:max-h-56 [&_svg]:w-full"
      role="img"
      aria-label="Sketch for this question"
      v-html="safeVisual"
    ></div>
    <!-- The ask panel's buttons: pills in a row that wraps. The first answer
         is the ink pill and the rest hairline pills, as the panel's "Yes" and
         "Change it"; once answered, the one picked is ink with a check and the rest fade. -->
    <div v-if="options.length" class="flex flex-wrap gap-2" role="group" aria-label="Answers">
      <button
        v-for="(option, i) in options"
        :key="option"
        type="button"
        class="question-option iw-press inline-flex min-h-9 max-w-full items-center gap-2 rounded-[18px] border px-4 py-1.5 text-left text-[13.5px] font-semibold leading-[1.35]
          ![transition:background-color_var(--iw-dur-2)_var(--iw-ease-out),border-color_var(--iw-dur-2)_var(--iw-ease-out),color_var(--iw-dur-2)_var(--iw-ease-out),opacity_var(--iw-dur-2)_var(--iw-ease-out)]
          focus-visible:shadow-iw-focus focus-visible:![outline:none] disabled:cursor-default"
        :class="[
          option === picked && 'question-option--picked',
          inked(option, i)
            ? 'border-transparent bg-[color:var(--fm-ink)] text-[color:var(--fm-on-ink)] enabled:hover:opacity-[0.86]'
            : 'border-[color:var(--fm-panel-line)] bg-transparent text-sl-text enabled:hover:border-sl-line-strong enabled:hover:bg-[color:var(--fm-panel-tint)]',
          disabled && option !== picked && 'opacity-60',
        ]"
        :data-picked="option === picked || undefined"
        :disabled="disabled"
        @click="emit('pick', option)"
      >
        <i v-if="option === picked" class="fas fa-check text-[11px]" aria-hidden="true"></i>
        {{ option }}
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import DOMPurify from 'isomorphic-dompurify'

const props = withDefaults(
  defineProps<{
    options?: string[]
    visual?: string
    /** Answered already, or the agent is busy: show the choices, but inert */
    disabled?: boolean
    /** The option the user went with, when it is known */
    picked?: string
  }>(),
  { options: () => [], visual: '', disabled: false, picked: '' }
)

const emit = defineEmits<{ (e: 'pick', option: string): void }>()

/** Which answer wears the ink pill: the one picked once there is one, the
 *  first while the question is open. An answered question that was answered
 *  in the user's own words inks none of them. */
function inked(option: string, index: number): boolean {
  if (props.picked) return option === props.picked
  return !props.disabled && index === 0
}

/** Plain SVG only: no scripts, no event handlers, no links out, no embedded
 *  HTML or images. What is left is shapes and text, which is all a sketch of
 *  a choice needs. */
const safeVisual = computed(() => {
  const raw = (props.visual || '').trim()
  if (!raw.toLowerCase().startsWith('<svg')) return ''
  return DOMPurify.sanitize(raw, {
    USE_PROFILES: { svg: true, svgFilters: true },
    FORBID_TAGS: ['a', 'image', 'foreignObject', 'use', 'style', 'script'],
    FORBID_ATTR: ['href', 'xlink:href', 'style'],
  })
})
</script>
