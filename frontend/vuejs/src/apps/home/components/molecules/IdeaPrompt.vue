<!--
  IdeaPrompt — the home page's call to action, shaped like the product.

  Instead of a "Start building" button, the visitor types what they want to
  build straight away. Submitting opens the create-an-app page, filled in from
  what they typed; with nothing typed it opens the projects page. Signed-out
  visitors go through sign-in first, and people with no AI account connected
  through Connect your AI. The text waits for them (see utils/pendingIdea).

  Enter submits; Shift+Enter adds a line. The textarea grows with its content.

  It renders on Home, About, Terms and Privacy. Its lower edge is lit like the
  nav bar's (shared/styles/lit-edge.css): the light rests under the submit
  button and slides to whichever button is pointed at or focused.
-->
<template>
  <form
    ref="form"
    class="lit-box isolate grid gap-[14px] overflow-hidden rounded-[24px] border border-sl-line bg-sl-surface p-[18px]
      [transition:border-color_0.2s_ease,box-shadow_0.2s_ease] max-[560px]:p-[14px]"
    :class="focused ? 'shadow-sl-prompt-focus' : 'shadow-sl-prompt'"
    @submit.prevent="submit"
    @pointerover="onPoint"
    @focusin="onPoint"
    @pointerleave="light()"
    @focusout="light()"
  >
    <label :for="inputId" class="sr-only">Describe what you want to build</label>
    <textarea
      :id="inputId"
      ref="input"
      v-model="text"
      class="block max-h-[14rem] w-full resize-none [border:0] bg-transparent px-1 pb-0 pt-1 font-sl
        leading-[1.5] text-sl-text [outline:none]"
      :class="size === 'md'
        ? 'min-h-[56px] text-[17px] placeholder:text-sl-faint'
        : 'min-h-[84px] text-[19px] placeholder:text-sl-placeholder max-[560px]:min-h-[92px] max-[560px]:text-[17px]'"
      rows="2"
      :placeholder="placeholder"
      @focus="onFocus"
      @blur="focused = false"
      @input="onInput"
      @keydown.enter.exact.prevent="submit"
    ></textarea>

    <div
      class="flex flex-wrap items-center justify-between gap-3"
      :class="size === 'md' ? 'pt-0 [border-top:0]' : 'border-t border-t-sl-line pt-3'"
    >
      <div v-if="suggestions.length" class="flex min-w-0 flex-wrap gap-2" role="group" aria-label="Start from an example">
        <button
          v-for="(s, index) in suggestions"
          :id="`${inputId}-suggestion-${index}`"
          :key="s.label"
          type="button"
          class="idea__chip btn btn--second btn--sm"
          @click="useSuggestion(s.text)"
        >
          <span class="text-sl-muted" aria-hidden="true">+</span>
          <span>{{ s.label }}</span>
        </button>
      </div>

      <div class="ml-auto flex items-center gap-3 max-[560px]:w-full">
        <span
          v-if="size === 'lg' && focused && text.trim().length > 0"
          class="hidden sm:inline-flex items-center gap-1 text-[12px] text-sl-faint select-none whitespace-nowrap"
        >
          <kbd class="rounded border border-sl-line px-1.5 py-0.5 font-sl text-[11px] font-medium text-sl-muted">Enter ↵</kbd>
          <span>to start</span>
        </span>
        <button
          :id="`${inputId}-submit`"
          type="submit"
          class="btn group max-[560px]:w-full"
        >
          <span>{{ submitLabel }}</span>
          <svg class="w-4 h-4 transition-transform duration-300 group-hover:translate-x-1" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 8l4 4m0 0l-4 4m4-4H3" />
          </svg>
        </button>
      </div>
    </div>

    <span ref="glow" class="lit-glow" aria-hidden="true"></span>
  </form>
</template>

<script>
import { defineComponent, ref, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/shared/stores/auth'
import { savePendingIdea, peekPendingIdea } from '@/apps/home/utils/pendingIdea'

export default defineComponent({
  name: 'IdeaPrompt',
  props: {
    inputId: { type: String, default: 'idea-prompt' },
    placeholder: { type: String, default: 'Describe what you want to build…' },
    // [{ label: 'Online store', text: 'An online store that sells ' }]
    suggestions: { type: Array, default: () => [] },
    submitLabel: { type: String, default: 'Start building' },
    size: { type: String, default: 'lg', validator: (v) => ['lg', 'md'].includes(v) },
    // Refill with an idea the visitor typed earlier this session — e.g. after
    // registering, which lands back on the home page rather than the form.
    restore: { type: Boolean, default: false }
  },
  emits: ['engage'],
  setup(props, { emit }) {
    const router = useRouter()
    const authStore = useAuthStore()
    const text = ref('')
    const focused = ref(false)
    const input = ref(null)
    const form = ref(null)
    const glow = ref(null)

    // Puts the light on the lower edge under a button (the submit button when
    // none is given). Its leading end moves faster than its trailing one, so it
    // stretches on the way, as the nav bar's does.
    let litAt = 0
    const light = (button, slide = true) => {
      const target = button ?? form.value?.querySelector('[type="submit"]')
      if (!target || !glow.value) return
      const panel = form.value.getBoundingClientRect()
      const box = target.getBoundingClientRect()
      const left = Math.max(0, box.left - panel.left - 14)
      const goingRight = left > litAt
      glow.value.style.setProperty('--glow-left', !slide ? '0s' : goingRight ? '0.46s' : '0.28s')
      glow.value.style.setProperty('--glow-right', !slide ? '0s' : goingRight ? '0.28s' : '0.46s')
      glow.value.style.left = `${left}px`
      glow.value.style.right = `${Math.max(0, panel.right - box.right - 14)}px`
      litAt = left
    }
    const onPoint = (event) => {
      const button = event.target.closest('button')
      if (button) light(button)
    }

    // The buttons move when the box changes width
    let observer
    onMounted(() => {
      light(undefined, false)
      if (typeof ResizeObserver === 'undefined') return
      observer = new ResizeObserver(() => light(undefined, false))
      observer.observe(form.value)
    })
    onBeforeUnmount(() => observer?.disconnect())

    const grow = () => {
      const el = input.value
      if (!el) return
      el.style.height = 'auto'
      el.style.height = `${el.scrollHeight}px`
    }

    const onFocus = () => {
      focused.value = true
      emit('engage')
    }

    const onInput = () => {
      grow()
      emit('engage')
    }

    const useSuggestion = async (starter) => {
      text.value = starter
      emit('engage')
      await nextTick()
      grow()
      const el = input.value
      if (el) {
        el.focus()
        el.setSelectionRange(starter.length, starter.length)
      }
    }

    const submit = () => {
      savePendingIdea(text.value)
      const name = text.value.trim() ? 'project-create' : 'projects'
      router.push(
        authStore.isAuthenticated
          ? { name }
          : { name: 'login', query: { redirect: router.resolve({ name }).fullPath } }
      )
    }

    onMounted(async () => {
      if (!props.restore) return
      const saved = peekPendingIdea()
      if (!saved) return
      text.value = saved
      emit('engage')
      await nextTick()
      grow()
    })

    return { text, focused, input, form, glow, light, onPoint, onFocus, onInput, useSuggestion, submit }
  }
})
</script>
