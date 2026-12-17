<!--
  DefaultModelsForm.vue — the models new coordinators and threads start on.

  Two groups, each a model, how much it thinks and, on a model that offers
  it (the OpenAI models, Luna among them), a Fast mode switch. Nothing is
  saved until "Set new default", which only reaches coordinators and threads
  started afterwards: anything already running keeps what it has, and one
  thread can still be changed from its own text box.

  The same form sits in the workspace settings and in Settings > Models, so
  both always show and save the same account-wide values.
-->
<template>
  <div class="default-models">
    <div v-if="defaultsStore.loading && !defaultsStore.loaded" role="status" aria-live="polite" class="py-6">
      <span class="sr-only">Loading your default models…</span>
      <div class="h-4 w-48 rounded-full bg-sl-chip-bg animate-pulse motion-reduce:animate-none" aria-hidden="true"></div>
    </div>

    <template v-else>
      <section
        v-for="group in GROUPS"
        :key="group.role"
        :aria-labelledby="`default-models-${group.role}`"
        class="default-models__group py-3.5 first:pt-0 border-t border-t-[color:var(--fm-panel-line,var(--sl-line))] first:border-t-0"
        :data-role="group.role"
      >
        <h3 :id="`default-models-${group.role}`" class="m-0 text-[13px] font-semibold text-sl-text">{{ group.title }}</h3>
        <p class="m-0 mt-0.5 text-[12px] leading-[1.45] text-sl-muted">{{ group.note }}</p>

        <p class="m-0 mt-3 text-[12px] font-semibold text-sl-muted">Model</p>
        <ModelChoice
          class="mt-1.5"
          :label="`${group.title} model`"
          :model-value="draft[group.role].model"
          @update:model-value="id => setModel(group.role, id)"
        />

        <p class="m-0 mt-3 text-[12px] font-semibold text-sl-muted">Thinking</p>
        <EffortChoice
          class="mt-1.5"
          :label="`${group.title} thinking`"
          :model-id="draft[group.role].model"
          :model-value="draft[group.role].effort as ReasoningEffort"
          @update:model-value="effort => (draft[group.role].effort = effort)"
        />

        <div
          v-if="offersFast(draft[group.role].model)"
          class="mt-3 flex items-center justify-between gap-3"
          :data-testid="`fast-mode-${group.role}`"
        >
          <div class="min-w-0">
            <p :id="`fast-mode-${group.role}-label`" class="m-0 text-[12px] font-semibold text-sl-text">Fast mode</p>
            <p class="m-0 mt-0.5 text-[12px] leading-[1.45] text-sl-muted">Replies come about twice as fast, and each one costs twice as much.</p>
          </div>
          <button
            type="button"
            role="switch"
            :aria-checked="draft[group.role].serviceTier === 'fast'"
            :aria-labelledby="`fast-mode-${group.role}-label`"
            class="default-models__switch iw-press relative shrink-0 w-10 h-6 rounded-full
              [transition:background-color_var(--iw-dur-2,0.2s)_ease] focus-visible:[outline:none] focus-visible:[box-shadow:var(--iw-focus-ring)]"
            :class="draft[group.role].serviceTier === 'fast' ? 'bg-sl-text' : 'bg-sl-chip-bg-hover'"
            @click="toggleFast(group.role)"
          >
            <span
              class="absolute top-0.5 left-0.5 w-5 h-5 rounded-full bg-white shadow-[0_1px_2px_rgba(0,0,0,0.2)]
                [transition:transform_var(--iw-dur-2,0.2s)_var(--iw-ease-out,ease)] motion-reduce:[transition:none]"
              :class="draft[group.role].serviceTier === 'fast' ? 'translate-x-4' : 'translate-x-0'"
              aria-hidden="true"
            ></span>
          </button>
        </div>
      </section>

      <div class="pt-3.5 border-t border-t-[color:var(--fm-panel-line,var(--sl-line))]">
        <p class="m-0 text-[12px] leading-[1.45] text-sl-muted">
          New defaults are used by coordinators and threads that start after you set them. Ones already running keep their own.
        </p>
        <!-- Ink primary, the composer's send recipe -->
        <button
          type="button"
          class="default-models__save iw-btn iw-press mt-3 w-full"
          :disabled="!changed || defaultsStore.saving"
          @click="save"
        >
          {{ defaultsStore.saving ? 'Saving…' : 'Set new default' }}
        </button>
        <p
          v-if="defaultsStore.error"
          class="m-0 mt-2 text-[12px] leading-[1.45] text-sl-bad"
          role="alert"
        >{{ defaultsStore.error }}</p>
        <p
          v-else-if="justSaved && !changed"
          class="default-models__saved m-0 mt-2 text-[12px] leading-[1.45] text-sl-muted"
          role="status"
        >New defaults set.</p>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import {
  useModelDefaultsStore,
  type DefaultsRole,
  type ModelDefaults,
} from '@/shared/stores/modelDefaults'
import { clampEffortToModel, supportsServiceTier, type ReasoningEffort } from '../../../types/services'
import EffortChoice from '../../molecules/sidebar/EffortChoice.vue'
import ModelChoice from '../../molecules/sidebar/ModelChoice.vue'
// The ink pill and press (.iw-btn, .iw-press), also outside the workspace.
import '../../../styles/workspace.css'

const GROUPS: { role: DefaultsRole; title: string; note: string }[] = [
  { role: 'coordinator', title: 'Coordinator', note: 'Talks with you and hands work to threads.' },
  { role: 'thread', title: 'Threads', note: 'Each one does a single job the coordinator hands it.' },
]

const defaultsStore = useModelDefaultsStore()

function copy(d: ModelDefaults): ModelDefaults {
  return { coordinator: { ...d.coordinator }, thread: { ...d.thread } }
}

const draft = reactive<ModelDefaults>(copy(defaultsStore.defaults))
const justSaved = ref(false)

// The saved values come in (or change in the other settings view): the
// form follows them while nothing is being edited.
watch(
  () => defaultsStore.defaults,
  saved => { Object.assign(draft, copy(saved)) },
  { deep: true }
)

const changed = computed(() =>
  (['coordinator', 'thread'] as DefaultsRole[]).some(role => {
    const a = draft[role]
    const b = defaultsStore.defaults[role]
    return a.model !== b.model || a.effort !== b.effort || a.serviceTier !== b.serviceTier
  })
)
watch(changed, isChanged => { if (isChanged) justSaved.value = false })

function offersFast(modelId: string): boolean {
  return supportsServiceTier(modelId, 'fast')
}

function setModel(role: DefaultsRole, modelId: string) {
  const side = draft[role]
  side.model = modelId
  // Max is Claude's alone, and Fast is the OpenAI models' alone.
  side.effort = clampEffortToModel(side.effort, modelId)
  if (!offersFast(modelId)) side.serviceTier = ''
}

function toggleFast(role: DefaultsRole) {
  const side = draft[role]
  side.serviceTier = side.serviceTier === 'fast' ? '' : 'fast'
}

async function save() {
  if (await defaultsStore.save(copy(draft))) justSaved.value = true
}

onMounted(() => { void defaultsStore.load() })
</script>
