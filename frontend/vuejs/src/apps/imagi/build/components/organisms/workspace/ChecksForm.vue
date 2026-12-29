<!--
  ChecksForm.vue — what this project's threads check before they finish.

  Threads already try their own work in the preview. Here the user adds what
  matters to them; every thread in this project, and the tester it asks to
  look at the app, reads it.
-->
<template>
  <form class="grid gap-3" data-testid="checks-form" @submit.prevent="save">
    <label for="project-checks" class="text-[13px] font-semibold text-sl-text">Always check</label>
    <textarea
      id="project-checks"
      v-model="draft"
      :class="[FIELD, 'min-h-[9rem] resize-y']"
      :maxlength="MAX_CHARS"
      :disabled="!loaded"
      placeholder="Prices show in dollars. The menu works on a phone. Orders can't be placed on Sundays."
      spellcheck="true"
    ></textarea>
    <button type="submit" class="btn w-full" :disabled="!loaded || saving || draft === saved" :aria-busy="saving || undefined">
      {{ saving ? 'Saving…' : 'Save checks' }}
    </button>
    <p v-if="error" class="m-0 text-[12px] leading-[1.45] text-sl-bad" role="alert">{{ error }}</p>
    <p v-else-if="justSaved && draft === saved" class="m-0 text-[12px] leading-[1.45] text-sl-muted" role="status">
      Saved. Threads use these from their next message.
    </p>
  </form>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ProjectService } from '../../../services/projectService'
import { useAgentStore } from '../../../stores/agentStore'

const MAX_CHARS = 2000
const FIELD = [
  'w-full py-2 px-3 border border-sl-line rounded-[0.625rem] bg-sl-card-bg text-sl-text text-[0.78125rem] max-md:text-base leading-[1.5]',
  '![outline:none] [transition:border-color_var(--iw-dur-2)_var(--iw-ease-out)] motion-reduce:[transition:none]',
  'hover:border-sl-line-strong focus:border-[color:color-mix(in_srgb,var(--sl-text)_45%,transparent)]',
]

const store = useAgentStore()
const draft = ref('')
const saved = ref('')
const loaded = ref(false)
const saving = ref(false)
const justSaved = ref(false)
const error = ref('')

onMounted(async () => {
  if (!store.projectId) return
  try {
    saved.value = draft.value = await ProjectService.getChecks(store.projectId)
    loaded.value = true
  } catch {
    error.value = "Your checks didn't load. Close settings and try again."
  }
})

async function save() {
  if (!store.projectId || saving.value) return
  saving.value = true
  error.value = ''
  try {
    saved.value = draft.value = await ProjectService.saveChecks(store.projectId, draft.value)
    justSaved.value = true
  } catch {
    error.value = "Your checks weren't saved. Try again."
  } finally {
    saving.value = false
  }
}
</script>
