<!--
  CreateProject.vue — the create-an-app page (/imagi/projects/new).

  Reached from the Create new app button on Projects, or from a home page prompt
  with an idea typed in, which fills in the steps it answers. It asks four things in
  order, as numbered steps on a hairline rail: what the app is called, what
  is it, how does it work, and how does it look (optional). A panel in a painted frame beside the steps keeps a live preview of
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

          <form id="create-project" novalidate @submit.prevent="createProject">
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
                      <svg v-if="nameDone" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12.5 4.5 4.5L19 7.5" /></svg>
                      <template v-else>01</template>
                    </span>
                    <label :class="STEP_TITLE" for="project-name">What&rsquo;s your app called?</label>
                    <p id="project-name-hint" :class="STEP_HINT">The name people will see. You can change it later.</p>
                    <div class="app-name" :class="[litField(fieldErrors.name), { 'is-filled': nameDone, 'is-invalid': fieldErrors.name }]">
                      <input
                        id="project-name"
                        ref="projectNameInput"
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

                  <!-- 02 — What the app is: what, who for, and its goal. -->
                  <div class="step" :class="[stepClass(2), stepRail(2), 'pb-[2.25rem]']">
                    <span class="step__node" :class="stepNode(2)" aria-hidden="true">
                      <svg v-if="descriptionDone" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12.5 4.5 4.5L19 7.5" /></svg>
                      <template v-else>02</template>
                    </span>
                    <label :class="STEP_TITLE" for="project-description">What is your app?</label>
                    <p id="project-description-hint" :class="STEP_HINT">
                      A few sentences: what your app is, who it&rsquo;s for, and what it should help them do.
                    </p>
                    <div :class="litField(fieldErrors.description)">
                      <textarea
                        id="project-description"
                        ref="projectDescriptionInput"
                        v-model="newProjectDescription"
                        rows="3"
                        :class="LIT_INPUT"
                        class="resize-none disabled:opacity-50 disabled:cursor-not-allowed"
                        placeholder="A stock tracker for everyday investors. It helps them see how their portfolio is doing at a glance, without reading financial reports."
                        :aria-describedby="`project-description-hint project-description-meter${fieldErrors.description ? ' project-description-error' : ''}`"
                        :aria-invalid="fieldErrors.description ? 'true' : undefined"
                        :disabled="isCreating"
                        @focus="focusedStep = 2"
                        @blur="focusedStep = null"
                      ></textarea>
                    </div>
                    <div class="mt-[0.85rem] flex items-center gap-[0.85rem]">
                      <span class="relative h-[3px] flex-1 overflow-hidden rounded-[3px] bg-sl-line" aria-hidden="true">
                        <span
                          class="absolute inset-0 origin-[left_center] [transition:transform_0.3s_ease,background-color_0.3s_ease] motion-reduce:[transition:none]"
                          :class="descriptionDone ? '[background:var(--day-meter)]' : 'bg-sl-text'"
                          :style="{ transform: `scaleX(${descriptionProgress})` }"
                        ></span>
                      </span>
                      <span id="project-description-meter" class="meter__label" :class="meterLabelClass(descriptionDone)" aria-live="polite">
                        <svg v-if="descriptionDone" class="h-[0.85rem] w-[0.85rem]" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7.5" /></svg>
                        {{ descriptionMeterLabel }}
                      </span>
                    </div>
                    <p v-if="fieldErrors.description" id="project-description-error" class="field-error mt-[0.6rem]" :class="FIELD_ERROR">{{ fieldErrors.description }}</p>
                  </div>

                  <!-- 03 — How the app works. Required: it is the functional
                       spec the first build plans every page from. -->
                  <div class="step" :class="[stepClass(3), stepRail(3), 'pb-[2.25rem]']">
                    <span class="step__node" :class="stepNode(3)" aria-hidden="true">
                      <svg v-if="detailsDone" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12.5 4.5 4.5L19 7.5" /></svg>
                      <template v-else>03</template>
                    </span>
                    <label :class="STEP_TITLE" for="project-details">How does it work?</label>
                    <p id="project-details-hint" :class="STEP_HINT">
                      The details of how it works: what people can do on it, the steps they go through,
                      and what it needs to keep track of. Imagi turns this into the plan for your app.
                    </p>
                    <div :class="litField(fieldErrors.app_details)">
                      <textarea
                        id="project-details"
                        ref="projectDetailsInput"
                        v-model="newProjectDetails"
                        rows="4"
                        :class="LIT_INPUT"
                        class="resize-none disabled:opacity-50 disabled:cursor-not-allowed"
                        placeholder="People add the stocks they own and how many shares. It shows the total value, today's change and a chart for each stock. Each morning it writes a short summary of what moved and why."
                        :aria-describedby="`project-details-hint project-details-meter${fieldErrors.app_details ? ' project-details-error' : ''}`"
                        :aria-invalid="fieldErrors.app_details ? 'true' : undefined"
                        :disabled="isCreating"
                        @focus="focusedStep = 3"
                        @blur="focusedStep = null"
                      ></textarea>
                    </div>
                    <div class="mt-[0.85rem] flex items-center gap-[0.85rem]">
                      <span class="relative h-[3px] flex-1 overflow-hidden rounded-[3px] bg-sl-line" aria-hidden="true">
                        <span
                          class="absolute inset-0 origin-[left_center] [transition:transform_0.3s_ease,background-color_0.3s_ease] motion-reduce:[transition:none]"
                          :class="detailsDone ? '[background:var(--day-meter)]' : 'bg-sl-text'"
                          :style="{ transform: `scaleX(${detailsProgress})` }"
                        ></span>
                      </span>
                      <span id="project-details-meter" class="meter__label" :class="meterLabelClass(detailsDone)" aria-live="polite">
                        <svg v-if="detailsDone" class="h-[0.85rem] w-[0.85rem]" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7.5" /></svg>
                        {{ detailsMeterLabel }}
                      </span>
                    </div>
                    <p v-if="fieldErrors.app_details" id="project-details-error" class="field-error mt-[0.6rem]" :class="FIELD_ERROR">{{ fieldErrors.app_details }}</p>
                  </div>

                  <!-- 04 — The starter design: the app's first design system.
                       Its large preview is the pinned one beside the steps. -->
                  <div class="step" :class="[stepClass(4), stepRail(4), 'pb-0 before:hidden']">
                    <span class="step__node" :class="stepNode(4)" aria-hidden="true">
                      <svg v-if="designDone" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12.5 4.5 4.5L19 7.5" /></svg>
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
                      :app-description="newProjectDescription.trim()"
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
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { DefaultLayout } from '@/shared/layouts'
import { useProjectStore } from '@/apps/imagi/build/stores/projectStore'
import { useNotification } from '@/shared/composables/useNotification'
import { useAuthStore } from '@/shared/stores/auth'
import { projectSlug } from '@/apps/imagi/build/utils/slug'
import { takePendingIdea } from '@/apps/home/utils/pendingIdea'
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
  schemeFor,
  type StarterDesign as StarterDesignValue,
} from '../utils/projectBrief'


const router = useRouter()
const projectStore = useProjectStore()
const authStore = useAuthStore()
const { showNotification } = useNotification()

// State
const newProjectName = ref('')
const newProjectDescription = ref('')
// Optional: the starter design (style, colours, fonts, theme, notes). Nothing
// chosen is fine — the build carries strong default design direction.
const newProjectDesign = ref<StarterDesignValue>(emptyDesign())
// Required: how the app works, in plain words. The initial build reads it as
// the app's functional brief.
const newProjectDetails = ref('')
const isCreating = ref(false)
const projectNameInput = ref<HTMLInputElement | null>(null)
const projectDescriptionInput = ref<HTMLTextAreaElement | null>(null)
const projectDetailsInput = ref<HTMLTextAreaElement | null>(null)

// The description and what the app does seed the initial AI build, so
// require enough signal to work with. Keep MIN_DESCRIPTION_LENGTH in sync with
// the backend (ProjectManager/api/serializers.py).
const MIN_DESCRIPTION_LENGTH = 20
const MIN_DETAILS_LENGTH = 20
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
type Field = 'name' | 'description' | 'app_details'
const FIELD_LABELS: Record<Field, string> = {
  name: 'App name',
  description: 'What is your app?',
  app_details: 'How does it work?',
}
const showErrors = ref(false)
const serverErrors = ref<Partial<Record<Field, string>>>({})
watch(newProjectName, () => { delete serverErrors.value.name })
watch(newProjectDescription, () => { delete serverErrors.value.description })
watch(newProjectDetails, () => { delete serverErrors.value.app_details })

const missingText = (length: number, min: number, empty: string, short: string) => {
  if (!length) return empty
  if (length < min) return `${short} (at least ${min} characters, ${min - length} to go).`
  return ''
}
const clientErrors = computed<Partial<Record<Field, string>>>(() => {
  const errors: Partial<Record<Field, string>> = {}
  if (!newProjectName.value.trim()) errors.name = 'Give your app a name.'
  const description = missingText(
    newProjectDescription.value.trim().length, MIN_DESCRIPTION_LENGTH,
    'Say what your app is and who it\u2019s for. Imagi uses this to build the first version.',
    'Add a little more about what your app is and who it\u2019s for',
  )
  if (description) errors.description = description
  const details = missingText(
    newProjectDetails.value.trim().length, MIN_DETAILS_LENGTH,
    'Say how your app works: what people can do on it and what it keeps track of.',
    'Add a little more about how your app works',
  )
  if (details) errors.app_details = details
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
  const input = {
    name: projectNameInput,
    description: projectDescriptionInput,
    app_details: projectDetailsInput,
  }[field].value
  input?.focus()
  input?.scrollIntoView?.({ block: 'center', behavior: 'smooth' })
}

// A step is done once its answer is enough to build from (any name at all
// for the first). The current one is the field being typed
// in, or else the first that still needs an answer.
const nameDone = computed(() => Boolean(newProjectName.value.trim()))
const descriptionLength = computed(() => newProjectDescription.value.trim().length)
const descriptionDone = computed(() => descriptionLength.value >= MIN_DESCRIPTION_LENGTH)
const detailsLength = computed(() => newProjectDetails.value.trim().length)
const detailsDone = computed(() => detailsLength.value >= MIN_DETAILS_LENGTH)
const designDone = computed(() => designIsSet(newProjectDesign.value))
type Step = 1 | 2 | 3 | 4
const focusedStep = ref<Step | null>(null)
const currentStep = computed(() =>
  focusedStep.value ??
    (!nameDone.value ? 1 : !descriptionDone.value ? 2 : !detailsDone.value ? 3 : 4)
)
const stepDone = { 1: nameDone, 2: descriptionDone, 3: detailsDone, 4: designDone } as const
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
const LIT_INPUT = 'block min-h-[7.5rem] w-full rounded-[12px] bg-transparent px-4 py-[14px] text-[15px] leading-[1.6] text-sl-text [border:0] placeholder:text-sl-placeholder focus:![outline:none]'
// How close an answer is to enough to build from.
const meterLabelClass = (done: boolean) => [
  'inline-flex items-center gap-[0.35rem] whitespace-nowrap text-[13px]',
  done ? 'font-semibold text-sl-text' : 'text-sl-muted',
]
const descriptionProgress = computed(() =>
  Math.min(1, descriptionLength.value / MIN_DESCRIPTION_LENGTH)
)
const meterLabel = (length: number, min: number) => {
  if (length >= min) return 'Enough to start'
  if (!length) return `At least ${min} characters`
  const left = min - length
  return `${left} more character${left === 1 ? '' : 's'}`
}
const descriptionMeterLabel = computed(() => meterLabel(descriptionLength.value, MIN_DESCRIPTION_LENGTH))
const detailsProgress = computed(() => Math.min(1, detailsLength.value / MIN_DETAILS_LENGTH))
const detailsMeterLabel = computed(() => meterLabel(detailsLength.value, MIN_DETAILS_LENGTH))

// The pinned preview: the app's own name and first sentence, in the picked
// style and colours (a quiet neutral app until something is picked).
const previewScheme = computed(() => schemeFor(newProjectDesign.value))
const previewText = computed(() => previewTextFor(newProjectDescription.value))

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

  // The name, what the app is and how it works all seed the first build.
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
      description: newProjectDescription.value.trim(), // Use the description value
      app_details: newProjectDetails.value.trim(),
      design_preferences: composeDesignPreferences(newProjectDesign.value), // Optional
    }

    const newProject = await projectStore.createProject(projectData)

    // Clear the create form after successful creation
    newProjectName.value = ''
    newProjectDescription.value = ''
    newProjectDetails.value = ''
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
      serverErrors.value = { ...error.fieldErrors }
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
  // and the cursor lands on the first one still to do.
  const brief = briefFromIdea(takePendingIdea())
  newProjectName.value = brief.name
  newProjectDescription.value = brief.description
  newProjectDetails.value = brief.details
  requestAnimationFrame(() => {
    const first = !nameDone.value ? projectNameInput
      : !descriptionDone.value ? projectDescriptionInput
      : projectDetailsInput
    first.value?.focus()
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
