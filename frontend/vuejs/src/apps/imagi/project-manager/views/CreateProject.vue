<!--
  CreateProject.vue — the create-an-app page (/imagi/projects/new).

  Reached from the Create new app button on Projects, or from a home page prompt
  with an idea typed in, which fills in the steps it answers. It asks four things in
  order, as numbered steps on a hairline rail: what the app is called, what
  is it (its functional requirements: what people do in it and what it keeps
  track of), how should it run (its non-functional ones, optional), and how
  does it look (optional). A panel in a painted frame beside the steps keeps a live preview of
  the app pinned while it is described, with the ink Create app button under
  it. Create app has the AI build the app and opens its workspace.

  Design: "Studio" in the Frame look (shared/styles/frame.css,
  with the shared pieces in styles/frame-projects.css). How does it look is
  the starter design (components/molecules/brief/StarterDesign.vue): a Style
  and a Colours dropdown, drawn in the pinned preview.

  This sits inside step 2 of 3 (Connect your AI, Projects, Workspace). While
  the server says no AI account is connected, a quiet note above the form
  points back to step 1. It never blocks the page.
-->
<template>
  <div class="frame projects-page create-page">
    <DefaultLayout>
      <div class="relative min-h-screen">
        <div class="relative">
          <!-- Step 1 still open: a quiet way back to Connect your AI -->
          <div v-if="noAiAccount" class="sl-wrap pt-6">
            <div class="ai-nudge pm-panel pm-nudge" role="note">
              <p class="m-0 text-[14px] leading-[1.5] text-[color:var(--sl-text)]">
                Connect ChatGPT so Imagi can build with your own plan.
              </p>
              <router-link
                id="projects-connect-ai"
                :to="{ name: 'ai-setup' }"
                class="btn btn--sm"
              >Connect an account</router-link>
            </div>
          </div>

          <form id="create-project" novalidate @submit.prevent="createProject" @focusin="typing = isTextField($event.target)">
            <!-- The page's title, under the way back to Projects. -->
            <section :class="OPENER">
              <div class="sl-wrap flex flex-col items-start gap-[14px]">
                <!-- Where this page sits: under Projects, with the way back. -->
                <nav aria-label="Breadcrumb" class="rise-item create-crumbs">
                  <ol class="m-0 flex list-none items-center gap-2 p-0 text-[14px] text-sl-muted">
                    <li>
                      <router-link
                        id="create-back"
                        :to="{ name: 'projects' }"
                        class="rounded-sm text-sl-muted underline decoration-transparent underline-offset-[3px] [transition:color_0.18s_ease,text-decoration-color_0.18s_ease] hover:text-sl-text hover:decoration-current focus-ring"
                      >Projects</router-link>
                    </li>
                    <li aria-hidden="true" class="text-sl-faint">/</li>
                    <li aria-current="page" class="text-sl-text">New app</li>
                  </ol>
                </nav>
                <h1 class="rise-item m-0 font-sl text-[clamp(32px,4.2vw,48px)] font-medium leading-[1.08] tracking-[-0.03em] text-sl-text" style="animation-delay: 60ms">
                  Create an app
                </h1>
                <p class="rise-item m-0 text-[15px] text-sl-muted" style="animation-delay: 90ms">
                  Four short steps, then Imagi builds the first version.
                </p>
              </div>
            </section>

            <!-- The steps on the left, the app pinned on the right -->
            <section class="relative pb-[clamp(104px,14vw,208px)]">
              <!-- The four steps on the left; on the right, the app as it is being
                   described, pinned under the navbar while the steps scroll,
                   with the button that creates it. One column below 960px,
                   the preview after the look. -->
              <div
                class="sl-wrap rise-item grid gap-[3rem] min-[960px]:grid-cols-[minmax(0,1fr)_minmax(0,1.08fr)] min-[960px]:[align-items:start] min-[960px]:gap-[clamp(2rem,4vw,3.5rem)]"
                style="animation-delay: 120ms"
              >
                <!-- The rail: a line down the left (each step's ::before) that
                     each step's node sits on. The segment below a node lights
                     once that step has its answer. -->
                <div class="grid min-w-0">
                  <!-- 01 — The app's name: a plain one-line field. -->
                  <div class="step" :class="[stepClass(1), stepRail(1), 'pb-[2.25rem]']">
                    <span class="step__node" :class="stepNode(1)" aria-hidden="true">
                      <svg v-if="stepDone[1].value" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12.5 4.5 4.5L19 7.5" /></svg>
                      <template v-else>01</template>
                    </span>
                    <label :class="STEP_TITLE" for="project-name">What&rsquo;s your app called?</label>
                    <p id="project-name-hint" :class="STEP_HINT">The name people will see. You can change it later.</p>
                    <div class="app-name" :class="[litField(fieldErrors.name), { 'is-filled': nameDone, 'is-invalid': fieldErrors.name }]">
                      <input
                        id="project-name"
                        v-model="newProjectName"
                        type="text"
                        :class="NAME_INPUT"
                        class="disabled:opacity-50 disabled:cursor-not-allowed"
                        placeholder="Pocket Portfolio"
                        :aria-describedby="fieldErrors.name ? 'project-name-hint project-name-error' : 'project-name-hint'"
                        :aria-invalid="fieldErrors.name ? 'true' : undefined"
                        autocomplete="off"
                        :disabled="isCreating"
                        @focus="focusedStep = 1"
                        @blur="focusedStep = null"
                      >
                    </div>
                    <p v-if="fieldErrors.name" id="project-name-error" class="field-error mt-[0.6rem]" :class="FIELD_ERROR">{{ fieldErrors.name }}</p>
                  </div>

                  <!-- 02 — What the app is: who it's for, what people can do in it
                       and what it keeps track of. The functional brief the first
                       build plans every page and the backend from. -->
                  <div class="step" :class="[stepClass(2), stepRail(2), 'pb-[2.25rem]']">
                    <span class="step__node" :class="stepNode(2)" aria-hidden="true">
                      <svg v-if="stepDone[2].value" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12.5 4.5 4.5L19 7.5" /></svg>
                      <template v-else>02</template>
                    </span>
                    <p :class="STEP_TITLE">What is your app?</p>
                    <p :class="STEP_HINT">Plain words are fine. The more you say, the closer the first version.</p>
                    <div class="grid gap-[1.1rem]">
                      <div v-for="question in BASICS" :key="question.id">
                        <label :class="QUESTION" :for="`project-${question.id}`">
                          {{ question.label }}
                          <span v-if="question.optional" class="font-normal text-sl-faint">Optional</span>
                        </label>
                        <div :class="litField(fieldErrors[question.id])">
                          <textarea
                            :id="`project-${question.id}`"
                            v-model="newProjectBasics[question.id]"
                            rows="2"
                            :class="LIT_INPUT"
                            class="resize-none disabled:opacity-50 disabled:cursor-not-allowed"
                            :placeholder="question.placeholder"
                            :aria-describedby="[question.id === 'idea' && 'project-idea-meter', fieldErrors[question.id] && `project-${question.id}-error`].filter(Boolean).join(' ') || undefined"
                            :aria-invalid="fieldErrors[question.id] ? 'true' : undefined"
                            :disabled="isCreating"
                            @focus="focusedStep = 2"
                            @blur="focusedStep = null"
                          ></textarea>
                        </div>
                        <div v-if="question.id === 'idea'" class="mt-[0.7rem] flex items-center gap-[0.85rem]">
                          <span class="relative h-[3px] flex-1 overflow-hidden rounded-[3px] bg-sl-line" aria-hidden="true">
                            <span
                              class="absolute inset-0 origin-[left_center] [transition:transform_0.3s_ease,background-color_0.3s_ease] motion-reduce:[transition:none]"
                              :class="ideaLeft ? 'bg-sl-text' : '[background:var(--day-meter)]'"
                              :style="{ transform: `scaleX(${Math.min(1, ideaLength / MIN_IDEA_LENGTH)})` }"
                            ></span>
                          </span>
                          <span id="project-idea-meter" class="whitespace-nowrap text-[13px]" :class="ideaLeft ? 'text-sl-muted' : 'font-semibold text-sl-text'" aria-live="polite">{{ ideaMeterLabel }}</span>
                        </div>
                        <p v-if="fieldErrors[question.id]" :id="`project-${question.id}-error`" class="field-error mt-[0.6rem]" :class="FIELD_ERROR">{{ fieldErrors[question.id] }}</p>
                      </div>
                    </div>
                  </div>

                  <!-- 03 — How the app should run: its non-functional
                       requirements, asked as quick taps. Optional, since
                       people often don't know yet. -->
                  <div class="step" :class="[stepClass(3), stepRail(3), 'pb-[2.25rem]']">
                    <span class="step__node" :class="stepNode(3)" aria-hidden="true">
                      <svg v-if="stepDone[3].value" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12.5 4.5 4.5L19 7.5" /></svg>
                      <template v-else>03</template>
                    </span>
                    <p :class="STEP_TITLE">
                      How should it run?
                      <span class="font-sl text-[13px] font-normal tracking-[0] text-sl-faint">Optional</span>
                    </p>
                    <p :class="STEP_HINT">
                      How busy it will get and how fast it has to be, so Imagi builds it to cope. A rough guess is fine.
                    </p>
                    <RunNeeds
                      v-model="newProjectRun"
                      :disabled="isCreating"
                      @focus="focusedStep = 3"
                      @blur="focusedStep = null"
                    />
                  </div>

                  <!-- 04 — The starter design: the app's first design system.
                       Its large preview is the pinned one beside the steps. -->
                  <div class="step" :class="[stepClass(4), stepRail(4), 'pb-0 before:hidden']">
                    <span class="step__node" :class="stepNode(4)" aria-hidden="true">
                      <svg v-if="stepDone[4].value" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12.5 4.5 4.5L19 7.5" /></svg>
                      <template v-else>04</template>
                    </span>
                    <p :class="STEP_TITLE">
                      How does it look?
                      <span class="font-sl text-[13px] font-normal tracking-[0] text-sl-faint">Optional</span>
                    </p>
                    <!-- "let Imagi choose" clears the look, so the build picks one itself. -->
                    <p :class="STEP_HINT">
                      Pick a style and colours and watch the preview change. Or
                      <button
                        type="button"
                        class="step__link p-0 [border:0] [font:inherit] text-sl-text underline decoration-sl-line-strong underline-offset-[3px] [transition:text-decoration-color_0.2s_ease] focus-ring
                          enabled:hover:decoration-current disabled:cursor-not-allowed disabled:opacity-50"
                        :disabled="isCreating" @click="newProjectDesign = emptyDesign()">let Imagi choose</button>.
                    </p>
                    <StarterDesign
                      v-model="newProjectDesign"
                      :app-name="newProjectName.trim()"
                      :app-description="newProjectBasics.idea.trim()"
                      :disabled="isCreating"
                      hide-preview
                      compact
                      @focus="focusedStep = 4"
                      @blur="focusedStep = null"
                    />
                  </div>
                </div>

                <!-- The app as it's being described, and the button that
                     creates it -->
                <aside class="studio__side min-w-0 min-[960px]:sticky min-[960px]:top-[calc(57px+1.5rem)]">
                <div class="fm-art fm-art--peach fm-art--close lit-box">
                <div class="pm-panel pm-studio w-full min-w-0">
                  <figure class="studio__preview m-0 grid gap-[10px]">
                    <figcaption class="pm-studio__caption">
                      Your app, as you answer
                      <span v-if="!designDone" class="font-normal text-[color:var(--sl-muted)] opacity-80">Imagi picks the look if you skip it</span>
                    </figcaption>
                    <StarterPreview
                      :style-id="newProjectDesign.style"
                      :scheme="previewScheme"
                      :app-name="newProjectName.trim()"
                      :app-text="previewText"
                    />
                  </figure>

                  <!-- Under the pinned preview, on a hairline: the ink Create app pill. -->
                  <div v-if="atProjectLimit" :class="CREATE_FOOT">
                    <!-- The limit note is something to read, not a footnote: `faint`
                         misses 4.5:1, so it takes `muted`. -->
                    <p class="create-note--limit max-w-[40ch] text-[13px] leading-[1.5] text-[color:var(--sl-muted)]">
                      You're at your plan's project limit. Delete a project to make room for a new one.
                    </p>
                  </div>
                  <div v-else :class="CREATE_FOOT">
                    <button
                      type="submit"
                      class="btn group create-submit"
                      :disabled="isCreating"
                      :aria-busy="isCreating || undefined"
                    >
                      <span v-if="isCreating">Creating&hellip;</span>
                      <template v-else>
                        <span>Create app</span>
                        <svg class="w-4 h-4 transition-transform duration-300 group-hover:translate-x-1 motion-reduce:transition-none" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 8l4 4m0 0l-4 4m4-4H3" />
                        </svg>
                      </template>
                    </button>
                    <!-- Why the app can't be created yet: beside each field, and listed
                         here. `bad`, not the light, so a problem never reads as a button. -->
                    <div v-if="errorFields.length" class="create-errors w-full border-l-2 border-l-sl-bad pl-[0.85rem] text-[13px] leading-[1.5] text-[color:var(--sl-text)]" role="alert">
                      <p>Your app can&rsquo;t be created yet. Check:</p>
                      <ul class="mt-[0.3rem]">
                        <li v-for="field in errorFields" :key="field">
                          <button type="button" class="create-errors__link text-sl-bad underline underline-offset-2" @click="focusField(field)">{{ FIELD_LABELS[field] }}</button>
                        </li>
                      </ul>
                    </div>
                    <p class="text-[13px] text-[color:var(--sl-muted)]">You can change everything later in the workspace.</p>
                  </div>
                </div>
                </div>
                </aside>
              </div>
            </section>
          </form>
        </div>
      </div>
    </DefaultLayout>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch, type Ref } from 'vue'
import { useRouter } from 'vue-router'
import { DefaultLayout } from '@/shared/layouts'
import { useProjectStore } from '@/apps/imagi/build/stores/projectStore'
import { useNotification } from '@/shared/composables/useNotification'
import { useAuthStore } from '@/shared/stores/auth'
import { projectSlug } from '@/apps/imagi/build/utils/slug'
import { takePendingIdea } from '@/apps/home/utils/pendingIdea'
import RunNeeds from '../components/molecules/brief/RunNeeds.vue'
import StarterDesign from '../components/molecules/brief/StarterDesign.vue'
import StarterPreview from '../components/molecules/brief/StarterPreview.vue'
import { useUsageStore } from '@/shared/stores/usage'
import { useAIAccountsStore } from '@/apps/imagi/build/stores/aiAccountsStore'
import '../styles/frame-projects.css'
import {
  emptyDesign,
  designIsSet,
  composeDesignPreferences,
  previewTextFor,
  briefFromIdea,
  composeDescription,
  composeRunNeeds,
  emptyBasics,
  emptyRunNeeds,
  schemeFor,
  type AppBasics,
  type RunNeeds as RunNeedsValue,
  type StarterDesign as StarterDesignValue,
} from '../utils/projectBrief'


const router = useRouter()
const projectStore = useProjectStore()
const authStore = useAuthStore()
const { showNotification } = useNotification()

// State
const newProjectName = ref('')
const newProjectBasics = ref<AppBasics>(emptyBasics())
// Optional: the starter design (style, colours, fonts, theme, notes). Nothing
// chosen is fine — the build carries strong default design direction.
const newProjectDesign = ref<StarterDesignValue>(emptyDesign())
// Optional: how the app should run (how many people, how quick, when it's
// busy). Sent as `app_details`.
const newProjectRun = ref<RunNeedsValue>(emptyRunNeeds())
const isCreating = ref(false)

// "What is your app?" as three short questions, its functional requirements.
// The first two need an answer, and the idea one long enough to start from.
// Keep its minimum in sync with the backend (ProjectManager/api/serializers.py).
const MIN_IDEA_LENGTH = 20
const BASICS: {
  id: keyof AppBasics
  label: string
  placeholder: string
  missing: string
  optional?: boolean
}[] = [
  {
    id: 'idea',
    label: 'What is it, and who is it for?',
    placeholder: 'A stock tracker for everyday investors who don\u2019t read financial reports.',
    missing: 'Say what your app is and who it\u2019s for.',
  },
  {
    id: 'actions',
    label: 'What can people do in it?',
    placeholder: 'Add the stocks they own, see the total value and today\u2019s change, and open a chart for each one.',
    missing: 'Say what people can do in your app.',
  },
  {
    id: 'records',
    label: 'What does it keep track of?',
    placeholder: 'Stocks, how many shares each person owns, and daily prices.',
    missing: '',
    optional: true,
  },
]
// The plan's project limit (Free has none today). Once the projects list has
// loaded and the plan is full, the Create app button gives way to a note
// instead of a create that the server would refuse. The server still enforces
// the limit; this only says so before the form is sent.
const usageStore = useUsageStore()
// Step 1 of the flow. Only a definite "none connected" from the server shows
// the note; unknown (null) shows nothing.
const aiAccounts = useAIAccountsStore()
const noAiAccount = computed(() => Array.isArray(aiAccounts.connected) && aiAccounts.connected.length === 0)
const atProjectLimit = computed(() =>
  Array.isArray(projectStore.projects) &&
  !usageStore.canCreateProject(projectStore.projects.length)
)

// Shared class lists. The opener is left-aligned: the way back, then the title.
const OPENER = 'sl-opener !pb-[clamp(48px,6vw,80px)]'
const FIELD_ERROR = 'text-[13px] leading-[1.5] text-sl-bad'
const CREATE_FOOT = 'pm-studio__foot flex flex-wrap items-center gap-x-[1.25rem] gap-y-[0.75rem]'

// What still stops the app being created, field by field. Nothing shows until
// the first Create app press; after that the messages follow what is typed and
// clear as each field is fixed. A field the server refused (a name already in
// use) keeps its reason until that field is edited.
type Field = 'name' | keyof AppBasics
const FIELD_LABELS: Record<Field, string> = {
  name: 'App name',
  idea: 'What is it, and who is it for?',
  actions: 'What can people do in it?',
  records: 'What does it keep track of?',
}
const showErrors = ref(false)
const serverErrors = ref<Partial<Record<Field, string>>>({})
watch(newProjectName, () => { delete serverErrors.value.name })
watch(newProjectBasics, () => { delete serverErrors.value.idea }, { deep: true })

// How close the idea is to enough to build from.
const ideaLength = computed(() => newProjectBasics.value.idea.trim().length)
const ideaLeft = computed(() => Math.max(0, MIN_IDEA_LENGTH - ideaLength.value))
const ideaMeterLabel = computed(() =>
  !ideaLength.value ? `At least ${MIN_IDEA_LENGTH} characters`
    : ideaLeft.value ? `${ideaLeft.value} more character${ideaLeft.value === 1 ? '' : 's'}`
      : 'Enough to start'
)
const clientErrors = computed<Partial<Record<Field, string>>>(() => {
  const errors: Partial<Record<Field, string>> = {}
  if (!newProjectName.value.trim()) errors.name = 'Give your app a name.'
  for (const question of BASICS) {
    if (!question.optional && !newProjectBasics.value[question.id].trim()) errors[question.id] = question.missing
  }
  if (!errors.idea && ideaLeft.value) errors.idea = `Say a little more about your app: ${ideaMeterLabel.value}.`
  return errors
})
const fieldErrors = computed<Partial<Record<Field, string>>>(() => ({
  ...(showErrors.value ? clientErrors.value : {}),
  ...serverErrors.value,
}))
const errorFields = computed(() =>
  (Object.keys(FIELD_LABELS) as Field[]).filter((field) => fieldErrors.value[field])
)
const focusField = (field?: Field) => {
  if (!field) return
  const input = document.getElementById(`project-${field}`)
  input?.focus()
  input?.scrollIntoView?.({ block: 'center', behavior: 'smooth' })
}

// A step is done once its answer is enough to build from (any name at all
// for the first). The current one is the field being typed
// in, or else the first that still needs an answer.
const nameDone = computed(() => Boolean(newProjectName.value.trim()))
const basicsDone = computed(() =>
  !ideaLeft.value && BASICS.every((q) => q.optional || newProjectBasics.value[q.id].trim())
)
const runDone = computed(() => Boolean(composeRunNeeds(newProjectRun.value)))
const designDone = computed(() => designIsSet(newProjectDesign.value))
type Step = 1 | 2 | 3 | 4
const focusedStep = ref<Step | null>(null)
const currentStep = computed(() =>
  focusedStep.value ??
    (!nameDone.value ? 1 : !basicsDone.value ? 2 : !runDone.value ? 3 : 4)
)
// A step gets its check once the person has finished typing in it, not at the
// first letter. A tap on an option checks it at once.
const typing = ref(false)
const isTextField = (el: EventTarget | null) =>
  el instanceof HTMLElement && el.matches('textarea, input:not([type="color"])')
const doneTyping = (step: Step, answered: Ref<boolean>) =>
  computed(() => answered.value && !(typing.value && focusedStep.value === step))
const stepDone = {
  1: doneTyping(1, nameDone),
  2: doneTyping(2, basicsDone),
  3: doneTyping(3, runDone),
  4: doneTyping(4, designDone),
} as const
const stepClass = (step: Step) => ({
  'is-done': stepDone[step].value,
  'is-current': currentStep.value === step,
})
// The rail: a hairline under each step's node (::before), mint once done.
const stepRail = (step: Step) => [
  "relative pl-[3.25rem] before:absolute before:bottom-[0.5rem] before:left-[15.5px] before:top-[2.5rem] before:w-px before:content-[''] before:[transition:background_0.3s_ease] motion-reduce:before:[transition:none]",
  stepDone[step].value ? 'before:bg-[color:var(--day-mint)]' : 'before:bg-sl-line-strong',
]
// The node: daylight mint with a tick once done, ringed in ink while current.
const stepNode = (step: Step) => [
  'absolute left-0 top-0 grid h-8 w-8 place-items-center rounded-[999px] border text-[13px] font-medium tabular-nums [&_svg]:h-[15px] [&_svg]:w-[15px] [transition:background_0.25s_ease,border-color_0.25s_ease,color_0.25s_ease,box-shadow_0.25s_ease] motion-reduce:[transition:none]',
  stepDone[step].value
    ? 'border-transparent [background:var(--day-done)] text-[color:var(--day-ink)]'
    : currentStep.value === step ? 'border-sl-text bg-sl-bg text-sl-text' : 'border-sl-line-strong bg-sl-bg text-sl-faint',
  currentStep.value === step && !stepDone[step].value && 'shadow-[0_0_0_4px_color-mix(in_srgb,var(--sl-text)_7%,transparent)]',
]
const STEP_TITLE = 'flex items-baseline gap-3 pt-[3px] font-sl text-[19px] font-semibold leading-[1.3] tracking-[-0.01em] text-sl-text'
const STEP_HINT = 'mx-0 mb-[14px] mt-[4px] text-[14px] leading-[1.55] text-sl-muted'
// The answers are written in hairline fields on the panel surface; the one
// being typed in takes an ink edge, and a problem turns the edge `bad`.
const litField = (invalid?: string) => [
  'rounded-[12px] border bg-[color:var(--sl-surface)] [transition:border-color_0.2s_ease,box-shadow_0.2s_ease] motion-reduce:[transition:none]',
  invalid
    ? 'border-sl-bad focus-within:shadow-[0_0_0_4px_color-mix(in_srgb,var(--sl-bad)_12%,transparent)]'
    : 'border-sl-line-strong hover:border-sl-muted focus-within:!border-sl-text focus-within:shadow-[0_0_0_4px_color-mix(in_srgb,var(--sl-text)_7%,transparent)]',
]
// The name: the same field, one line high.
const NAME_INPUT = 'block w-full rounded-[12px] bg-transparent px-4 py-[13px] text-[16px] font-medium leading-[1.4] text-sl-text [border:0] placeholder:font-normal placeholder:text-sl-placeholder focus:![outline:none]'
const QUESTION = 'mb-[0.5rem] flex items-baseline gap-2 text-[13px] font-semibold text-sl-text'
// Two lines to start, growing with the answer so a long one stays in view.
const LIT_INPUT = 'block min-h-[72px] max-h-[18rem] w-full [field-sizing:content] rounded-[12px] bg-transparent px-4 py-[12px] text-[15px] leading-[1.6] text-sl-text [border:0] placeholder:text-sl-placeholder focus:![outline:none]'
// The pinned preview: the app's own name and first sentence, in the picked
// style and colours (a quiet neutral app until something is picked).
const previewScheme = computed(() => schemeFor(newProjectDesign.value))
const previewText = computed(() => previewTextFor(newProjectBasics.value.idea))

defineOptions({ name: 'CreateProject' })

/**
 * Create a new project
 */
async function createProject() {
  if (!authStore.isAuthenticated) {
    showNotification({
      message: 'Please log in to create projects',
      type: 'error'
    })
    return
  }

  // The first build can't start without a name and what the app is.
  // Anything missing is said beside its field, and the first one gets focus.
  showErrors.value = true
  if (errorFields.value.length) {
    focusField(errorFields.value[0])
    return
  }

  isCreating.value = true

  try {
    // Create a properly formatted project data object with name and description
    const projectData = {
      name: newProjectName.value.trim(),
      description: composeDescription(newProjectBasics.value),
      app_details: composeRunNeeds(newProjectRun.value), // Optional
      design_preferences: composeDesignPreferences(newProjectDesign.value), // Optional
    }

    const newProject = await projectStore.createProject(projectData)

    // Clear the create form after successful creation
    newProjectName.value = ''
    newProjectBasics.value = emptyBasics()
    newProjectRun.value = emptyRunNeeds()
    newProjectDesign.value = emptyDesign()
    showErrors.value = false

    // Log project information to debug any ID issues
    console.debug('Created project details:', {
      project: newProject,
      id: newProject.id,
      idType: typeof newProject.id
    })

    // Straight into the build workspace: it shows the home page being built
    // and opens the app the moment it lands, while the other pages finish.
    router.push({
      name: 'builder-workspace',
      params: { projectName: projectSlug(newProject) }
    })

  } catch (error: any) {
    // A refusal may be the plan's project limit; refresh the plan so the
    // brief switches to its limit note.
    void usageStore.fetchUsage()
    // The form reports its own failure; the store's error is for the list,
    // which would otherwise swap the projects for a load error.
    projectStore.clearError()
    if (error?.fieldErrors) {
      const { description, ...others } = error.fieldErrors
      serverErrors.value = { ...others, ...(description && { idea: description }) }
      if (errorFields.value.length) focusField(errorFields.value[0])
    } else {
      showNotification({
        message: error?.message || 'Failed to create project',
        type: 'error'
      })
    }
  } finally {
    isCreating.value = false
  }
}

// The plan's limit needs the number of projects; the list itself lives on
// Projects. A failed load only leaves the limit note unshown, and the server
// still refuses a create over the limit.
onMounted(async () => {
  if (!authStore.isAuthenticated) return
  void usageStore.fetchUsage()
  void aiAccounts.fetchConnected(true)
  // An idea typed into the home page's prompt fills in the steps it answers,
  // and the cursor lands on the name until there is one, then on the first question left.
  const brief = briefFromIdea(takePendingIdea())
  newProjectName.value = brief.name
  newProjectBasics.value = { ...emptyBasics(), idea: brief.idea, actions: brief.actions }
  requestAnimationFrame(() => {
    const next = !nameDone.value ? 'name' : BASICS.find((q) => !newProjectBasics.value[q.id].trim())?.id
    document.getElementById(`project-${next ?? 'idea'}`)?.focus()
  })
  if (projectStore.isAuthenticated !== authStore.isAuthenticated) {
    projectStore.setAuthenticated(authStore.isAuthenticated)
  }
  try {
    await projectStore.fetchProjects()
  } catch (error) {
    console.warn('Could not load projects for the plan limit:', error)
  }
})
</script>

<style scoped>
/* The spinner's turn. Keyframes stay CSS: scoped keyframe names are hashed,
   so a utility can't reference them. */
.spinner {
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .spinner {
    animation: none;
  }
}
</style>
