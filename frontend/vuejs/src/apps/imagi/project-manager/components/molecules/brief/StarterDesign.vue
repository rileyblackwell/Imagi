<!--
  StarterDesign.vue — the create page's How does it look step: the app's
  first design system, as two dropdowns.

  Style (fonts, corners and card treatment) and Colours (one of the schemes,
  two of them dark, or the founder's own brand colour) are each a native
  select, so they stay small on the page and work well on a phone. Each starts
  on "Let Imagi choose". The picked style's one line shows under its dropdown,
  and a mark inside each field (the style's own "Aa", the scheme's dot) shows
  the pick at a glance. A large preview below follows both (unless the page
  shows its own, as the create page's pinned Studio preview does, with
  hide-preview), and a quiet "Add a note" opens a box for anything the
  presets don't cover. "let Imagi choose" in the step's hint (CreateProject.vue)
  clears both.

  The parent turns the value into text for the build with
  composeDesignPreferences (utils/projectBrief.ts).
-->
<template>
  <div class="design grid gap-[1.25rem]" :class="{ 'design--compact': compact }">
    <div class="grid gap-[0.85rem] min-[560px]:grid-cols-2">
      <!-- Style -->
      <div class="m-0 grid min-w-0 content-start gap-[0.5rem]">
        <label for="design-style" :class="LABEL">Style</label>
        <div class="pick relative">
          <span
            class="pick__mark pointer-events-none absolute left-[14px] top-1/2 w-[1.5rem] -translate-y-1/2 text-center text-[16px] leading-none text-sl-text"
            :style="selectedStyle ? { fontFamily: selectedStyle.preview.head, fontWeight: selectedStyle.preview.weight } : undefined"
            aria-hidden="true"
          >Aa</span>
          <select
            id="design-style"
            :class="SELECT"
            :value="modelValue.style ?? ''"
            aria-describedby="design-style-line"
            :disabled="disabled"
            @change="set('style', ($event.target as HTMLSelectElement).value || null)"
            @focus="$emit('focus')"
            @blur="$emit('blur')"
          >
            <option value="">Let Imagi choose</option>
            <option v-for="style in STYLES" :key="style.id" :value="style.id">{{ style.label }}</option>
          </select>
          <svg :class="CHEVRON" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
        </div>
        <p id="design-style-line" :class="LINE">{{ selectedStyle ? selectedStyle.line : 'Fonts and shapes come with the style.' }}</p>
      </div>

      <!-- Colours -->
      <div class="m-0 grid min-w-0 content-start gap-[0.5rem]">
        <label for="design-colour" :class="LABEL">Colours</label>
        <div class="pick relative">
          <span
            class="pick__mark pointer-events-none absolute left-[16px] top-1/2 h-[1.15rem] w-[1.15rem] -translate-y-1/2 rounded-[999px]"
            :class="selectedScheme ? 'shadow-[0_0_0_1px_var(--sl-line-strong)]' : 'border-[1.5px] border-dashed border-sl-line-strong'"
            :style="selectedScheme ? { background: dotFill(selectedScheme) } : undefined"
            aria-hidden="true"
          ></span>
          <select
            id="design-colour"
            :class="SELECT"
            :value="modelValue.scheme ?? ''"
            aria-describedby="design-colour-line"
            :disabled="disabled"
            @change="set('scheme', ($event.target as HTMLSelectElement).value || null)"
            @focus="$emit('focus')"
            @blur="$emit('blur')"
          >
            <option value="">Let Imagi choose</option>
            <option v-for="option in schemeOptions" :key="option.id" :value="option.id">{{ optionLabel(option) }}</option>
          </select>
          <svg :class="CHEVRON" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
        </div>
        <p id="design-colour-line" :class="LINE">{{ colourLine }}</p>
      </div>
    </div>

    <label v-if="isCustom" class="brand flex items-center gap-[0.75rem] text-[0.85rem] text-sl-muted">
      <input
        type="color"
        class="h-[2.25rem] w-[2.25rem] flex-none cursor-pointer rounded-[0.6rem] border border-sl-line-strong bg-transparent bg-none p-0
          [&::-webkit-color-swatch-wrapper]:p-[3px] [&::-webkit-color-swatch]:rounded-[0.4rem] [&::-webkit-color-swatch]:[border:0]"
        :value="modelValue.brandColor"
        :disabled="disabled"
        aria-label="Brand colour"
        @input="set('brandColor', ($event.target as HTMLInputElement).value)"
      >
      <span>Pick your brand colour and Imagi builds the scheme around it.</span>
    </label>

    <figure v-if="!hidePreview && (modelValue.style || modelValue.scheme)" class="preview m-0 grid min-w-0 gap-[0.65rem]">
      <figcaption :class="LABEL">Your app</figcaption>
      <StarterPreview
        :style-id="modelValue.style"
        :scheme="scheme"
        :app-name="appName"
        :app-text="previewText"
      />
    </figure>
    <p v-else-if="!hidePreview" class="text-[0.85rem] text-sl-muted">Nothing picked yet. Imagi chooses a look that fits your app.</p>

    <div v-if="notesOpen" class="m-0 grid min-w-0 gap-[0.65rem]">
      <label :class="LABEL" for="project-design">Anything else about the look?</label>
      <textarea
        id="project-design"
        ref="notesField"
        :value="modelValue.notes"
        rows="2"
        class="pm-field resize-none disabled:opacity-50 disabled:cursor-not-allowed"
        placeholder="Your logo’s colours, or a site whose look you like."
        :disabled="disabled"
        @input="set('notes', ($event.target as HTMLTextAreaElement).value)"
        @focus="$emit('focus')"
        @blur="$emit('blur')"
      ></textarea>
    </div>
    <div v-else>
      <!-- The quiet way to add words about the look -->
      <button
        type="button"
        class="note-btn inline-flex h-8 items-center gap-[0.5rem] rounded-[999px] border border-sl-line-strong bg-transparent px-[14px] text-[13px] font-semibold text-sl-text
          [transition:background_0.2s_ease,border-color_0.2s_ease] enabled:hover:border-sl-muted enabled:hover:bg-sl-chip-bg
          disabled:cursor-not-allowed disabled:opacity-50 motion-reduce:[transition:none] focus-ring"
        :disabled="disabled"
        @click="openNotes"
      >
        Add a note about the look
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import StarterPreview from './StarterPreview.vue'
import '../../../styles/frame-projects.css'
import {
  STYLES,
  SCHEMES,
  CUSTOM_SCHEME_ID,
  customScheme,
  schemeFor,
  type ColourScheme,
  previewTextFor,
  type StarterDesign,
} from '../../../utils/projectBrief'

const props = defineProps<{
  modelValue: StarterDesign
  appName?: string
  /** What the app is (step 2), shown as the sample screen's intro text. */
  appDescription?: string
  disabled?: boolean
  /** The page shows the large preview itself, so leave it out here. */
  hidePreview?: boolean
  /** Narrow column (kept for callers; the dropdowns fit any width). */
  compact?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: StarterDesign): void
  (e: 'focus'): void
  (e: 'blur'): void
}>()

const LABEL = 'text-[13px] font-semibold text-sl-text'
const LINE = 'm-0 text-[12.5px] leading-[1.45] text-sl-muted'
// A dropdown in the Frame field look: a hairline 12px box, room on the left
// for the pick's mark and on the right for the chevron. 16px text on a phone
// so focusing it doesn't zoom the page. The padding and text size are marked
// important because `.projects-page .pm-field` (two classes) would otherwise
// win over a single utility class, and the option's text would then run under
// the mark and the chevron.
const SELECT = 'pm-field pick__select h-[46px] cursor-pointer appearance-none truncate !py-0 !pl-[3rem] !pr-[2.5rem] !text-[14.5px] !leading-[44px] font-medium max-[640px]:!text-[16px] disabled:cursor-not-allowed disabled:opacity-50'
const CHEVRON = 'pointer-events-none absolute right-[14px] top-1/2 h-[16px] w-[16px] -translate-y-1/2 text-sl-muted'

const set = <K extends keyof StarterDesign>(key: K, value: StarterDesign[K]) =>
  emit('update:modelValue', { ...props.modelValue, [key]: value })

const selectedStyle = computed(() => STYLES.find((s) => s.id === props.modelValue.style) ?? null)
const scheme = computed(() => schemeFor(props.modelValue))
const selectedScheme = computed(() => (props.modelValue.scheme ? scheme.value : null))
const isCustom = computed(() => props.modelValue.scheme === CUSTOM_SCHEME_ID)
const schemeOptions = computed<ColourScheme[]>(() => [...SCHEMES, customScheme(props.modelValue.brandColor)])

const optionLabel = (s: ColourScheme) =>
  s.id === CUSTOM_SCHEME_ID ? 'Your brand colour' : s.dark ? `${s.label} (dark)` : s.label
const colourLine = computed(() => {
  if (!props.modelValue.scheme) return 'Light or dark comes with the colours.'
  if (isCustom.value) return 'Built around your own colour.'
  return selectedScheme.value?.dark ? 'A dark app.' : 'A light app.'
})

// A dot shows the scheme as primary, accent and background slices.
const dotFill = (s: ColourScheme) =>
  `conic-gradient(from 225deg, ${s.primary} 0 50%, ${s.accent} 50% 75%, ${s.background} 75% 100%)`

const previewText = computed(() => previewTextFor(props.appDescription))

// The note box stays folded until asked for, or while it holds a note.
const notesOpen = ref(Boolean(props.modelValue.notes.trim()))
const notesField = ref<HTMLTextAreaElement | null>(null)
const openNotes = async () => {
  notesOpen.value = true
  await nextTick()
  notesField.value?.focus()
}

// The styles' own fonts, loaded only on the page that shows them.
const FONTS_ID = 'starter-design-fonts'
const FONTS_HREF =
  'https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,400..700&family=Bricolage+Grotesque:opsz,wght@12..96,500..800&family=Hanken+Grotesk:wght@400..700&family=Nunito:wght@500..900&family=Fredoka:wght@500..700&family=DM+Serif+Display&family=Space+Mono:wght@400;700&family=Sora:wght@400..700&family=JetBrains+Mono:wght@500&display=swap'
onMounted(() => {
  if (typeof document === 'undefined' || document.getElementById(FONTS_ID)) return
  const link = document.createElement('link')
  link.id = FONTS_ID
  link.rel = 'stylesheet'
  link.href = FONTS_HREF
  document.head.appendChild(link)
})
</script>
