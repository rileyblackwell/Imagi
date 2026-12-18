<!--
  ProjectMemoryPanel.vue — the project's shared memory, as the user sees it.

  What the coordinator and every thread know about the app: a short summary,
  then titled memories in four folders. Agents read the summary and the
  titles, and open a memory's details only when they need them, so this view
  shows the same: a title opens to its details and its actions. Keep holds a
  memory as it is (saving on its own and the daily tidy-up leave it alone),
  Edit changes it, Remove takes it out. Threads' memories still waiting for
  their work to land, and recent changes, each with Undo, come last.

  One thing is edited at a time (the summary, a new memory or one memory),
  so the view has one lit button.

  It lives in the threads pane, opened from its header, because it belongs
  to the threads: it is the one thing they all share.
-->
<template>
  <div class="flex flex-col gap-2.5 pt-3 px-2.5 pb-4">
    <p class="px-0.5 text-[0.75rem] leading-[1.5] text-sl-muted">
      What the coordinator and every thread know about your app. It saves what
      matters as you work and tidies itself once a day. You can change
      anything here.
    </p>

    <p v-if="!memory" class="py-2 px-1 text-[0.6875rem] text-sl-muted">Loading memory…</p>

    <template v-else>
      <p v-if="error" class="px-1 text-[0.6875rem] text-sl-bad" role="alert">{{ error }}</p>

      <!-- The summary: the few lines every agent reads first -->
      <section class="flex flex-col gap-1">
        <div :class="[HEAD, 'pt-1']">
          <span :class="HEAD_LABEL">Summary</span>
          <span :class="HEAD_RULE"></span>
          <button
            v-if="form?.kind !== 'summary'"
            type="button"
            :class="SMALL_BTN"
            aria-label="Edit the summary"
            @click="startSummary"
          >
            <i class="fas fa-pen text-[0.5rem]" aria-hidden="true"></i>
            Edit
          </button>
        </div>
        <form
          v-if="form?.kind === 'summary'"
          class="flex flex-col gap-1.5"
          data-test="summary-form"
          @submit.prevent="save"
        >
          <textarea
            ref="summaryField"
            v-model="draftBody"
            :class="[FIELD, 'min-h-[7rem] resize-y']"
            aria-label="Summary"
            spellcheck="true"
            @keydown.meta.enter.prevent="save"
            @keydown.ctrl.enter.prevent="save"
          ></textarea>
          <p class="px-0.5 text-right text-[0.6875rem] text-sl-muted">
            <span :class="draftBody.length > memory.summary_max_chars && 'text-sl-wait'">
              {{ draftBody.length.toLocaleString() }} / {{ memory.summary_max_chars.toLocaleString() }} characters
            </span>
          </p>
          <div :class="FORM_BUTTONS">
            <button type="button" :class="QUIET_BTN" @click="closeForm">Cancel</button>
            <button type="submit" :class="LIT_BTN" :disabled="saving">Save</button>
          </div>
        </form>
        <p
          v-else-if="memory.summary"
          class="py-2 px-3 rounded-xl bg-sl-card-bg border border-sl-line text-[0.78125rem] leading-[1.5] text-sl-text whitespace-pre-line [overflow-wrap:anywhere]"
          data-test="summary"
        >{{ memory.summary }}</p>
        <p v-else class="pt-0.5 px-1.5 pb-1 text-[0.6875rem] text-sl-faint">
          No summary yet. The daily tidy-up writes one, or you can.
        </p>
      </section>

      <!-- The folders, each a list of titled memories -->
      <section
        v-for="folder in memory.folders"
        :key="folder.id"
        class="flex flex-col gap-1"
        :data-test="`folder-${folder.id}`"
      >
        <div :class="[HEAD, 'pt-2']">
          <span :class="HEAD_LABEL">{{ folder.label }}</span>
          <span v-if="folder.entries.length" :class="COUNT">{{ folder.entries.length }}</span>
          <span :class="HEAD_RULE"></span>
          <button
            v-if="!addingTo(folder.id)"
            type="button"
            :class="SMALL_BTN"
            :aria-label="`Add a memory to ${folder.label}`"
            @click="startAdd(folder.id)"
          >
            <i class="fas fa-plus text-[0.5rem]" aria-hidden="true"></i>
            Add
          </button>
        </div>

        <form
          v-if="addingTo(folder.id)"
          class="flex flex-col gap-1.5"
          data-test="entry-form"
          @submit.prevent="save"
        >
          <input
            ref="titleField"
            v-model="draftTitle"
            type="text"
            :class="FIELD"
            maxlength="100"
            placeholder="Title, like “Colours are navy and coral”"
            aria-label="Title"
          />
          <textarea
            v-model="draftBody"
            :class="[FIELD, 'min-h-[5rem] resize-y']"
            maxlength="1500"
            placeholder="Details (optional)"
            aria-label="Details"
            spellcheck="true"
            @keydown.meta.enter.prevent="save"
            @keydown.ctrl.enter.prevent="save"
          ></textarea>
          <div :class="FORM_BUTTONS">
            <button type="button" :class="QUIET_BTN" @click="closeForm">Cancel</button>
            <button type="submit" :class="LIT_BTN" :disabled="saving">Save</button>
          </div>
        </form>

        <ul v-if="folder.entries.length" class="flex flex-col">
          <li v-for="entry in folder.entries" :key="entry.id" class="flex flex-col" :data-test="`entry-${entry.id}`">
            <form
              v-if="editingId === entry.id"
              class="flex flex-col gap-1.5 py-1"
              data-test="entry-form"
              @submit.prevent="save"
            >
              <input
                ref="titleField"
                v-model="draftTitle"
                type="text"
                :class="FIELD"
                maxlength="100"
                aria-label="Title"
              />
              <textarea
                v-model="draftBody"
                :class="[FIELD, 'min-h-[5rem] resize-y']"
                maxlength="1500"
                placeholder="Details (optional)"
                aria-label="Details"
                spellcheck="true"
                @keydown.meta.enter.prevent="save"
                @keydown.ctrl.enter.prevent="save"
              ></textarea>
              <div :class="FORM_BUTTONS">
                <button type="button" :class="QUIET_BTN" @click="closeForm">Cancel</button>
                <button type="submit" :class="LIT_BTN" :disabled="saving">Save</button>
              </div>
            </form>

            <template v-else>
              <!-- A memory's title, with its diamond tick. Saved on its own
                   since the user last looked: the info tone, quietly. -->
              <button
                type="button"
                :class="[
                  ROW,
                  fresh.has(entry.path)
                    ? 'bg-[color:color-mix(in_srgb,var(--sl-cool)_9%,transparent)] before:bg-sl-cool'
                    : 'before:bg-sl-line-strong hover:bg-sl-chip-bg',
                ]"
                :aria-expanded="opened === entry.id"
                data-test="entry-title"
                @click="toggle(entry.id)"
              >
                <span class="flex-1 min-w-0 text-sl-text">{{ entry.title }}</span>
                <i
                  v-if="entry.kept"
                  class="fas fa-thumbtack shrink-0 mt-[0.3125rem] text-[0.5625rem] text-sl-muted"
                  title="Kept"
                  aria-label="Kept"
                ></i>
                <i
                  :class="[
                    'fas fa-chevron-down shrink-0 mt-[0.3125rem] text-[0.5rem] text-sl-faint',
                    '[transition:transform_var(--iw-dur-3)_var(--iw-ease-out)] motion-reduce:[transition:none]',
                    opened === entry.id && '[transform:rotate(180deg)]',
                  ]"
                  aria-hidden="true"
                ></i>
              </button>

              <div
                v-if="opened === entry.id"
                class="flex flex-col gap-1.5 pt-0.5 pr-1.5 pb-2 pl-[1.125rem]"
                data-test="entry-details"
              >
                <p
                  v-if="entry.body"
                  class="text-[0.75rem] leading-[1.5] text-sl-muted whitespace-pre-line [overflow-wrap:anywhere]"
                >{{ entry.body }}</p>
                <p v-if="entry.kept" class="text-[0.6875rem] leading-[1.45] text-sl-faint">
                  Kept, so saving on its own and the daily tidy-up leave it as it is.
                </p>
                <div class="flex flex-wrap items-center gap-1.5">
                  <button
                    type="button"
                    :class="SMALL_BTN"
                    :aria-pressed="entry.kept"
                    :disabled="busy"
                    data-test="keep"
                    @click="setKept(entry)"
                  >
                    <i class="fas fa-thumbtack text-[0.5rem]" aria-hidden="true"></i>
                    {{ entry.kept ? 'Stop keeping' : 'Keep' }}
                  </button>
                  <button type="button" :class="SMALL_BTN" :disabled="busy" data-test="edit" @click="startEdit(entry)">
                    <i class="fas fa-pen text-[0.5rem]" aria-hidden="true"></i>
                    Edit
                  </button>
                  <button
                    type="button"
                    :class="[SMALL_BTN, 'hover:!text-sl-bad']"
                    :disabled="busy"
                    data-test="remove"
                    @click="remove(entry)"
                  >
                    <i class="fas fa-trash text-[0.5rem]" aria-hidden="true"></i>
                    Remove
                  </button>
                </div>
              </div>
            </template>
          </li>
        </ul>
        <p v-else-if="!addingTo(folder.id)" class="pt-0.5 px-1.5 pb-1 text-[0.6875rem] text-sl-faint">Nothing yet</p>
      </section>

      <div
        v-if="total === 0 && !memory.summary && !form"
        class="mt-1 pt-4 px-3.5 pb-[1.125rem] border border-dashed border-sl-line-strong rounded-[0.875rem] text-center"
      >
        <p class="text-[0.875rem] font-semibold text-sl-text">Nothing saved yet</p>
        <p class="mt-1 text-[0.6875rem] leading-[1.45] text-sl-muted">
          As you chat with the coordinator and threads finish, what later work
          should know is saved here, so every new thread starts knowing it.
        </p>
      </div>

      <!-- Threads' memories: saved when each thread's work lands. Not saved
           yet: drawn but not filled, like a thread that has not started. -->
      <template v-if="memory.pending.length">
        <div :class="[HEAD, 'pt-2']">
          <span :class="HEAD_LABEL">Saves when its thread lands</span>
          <span :class="HEAD_RULE"></span>
        </div>
        <ul class="flex flex-col gap-1">
          <li v-for="item in memory.pending" :key="item.thread.id" :class="[CHANGE, 'border-dashed bg-sl-chip-bg']">
            <p :class="BYLINE">{{ item.thread.title || 'A thread' }}</p>
            <p v-for="(note, i) in item.notes" :key="i" :class="[DIFF, 'text-sl-text']">
              <span :class="[DIFF_MARK, 'text-sl-ok']" aria-hidden="true">+</span><span>{{ note.title || note.text }}</span>
            </p>
          </li>
        </ul>
      </template>

      <!-- Where each memory came from, newest first, each change undoable -->
      <template v-if="memory.changes.length">
        <div :class="[HEAD, 'pt-4']">
          <span :class="HEAD_LABEL">Recent changes</span>
          <span :class="HEAD_RULE"></span>
        </div>
        <ul class="flex flex-col gap-1">
          <li
            v-for="change in memory.changes"
            :key="change.id"
            :class="[CHANGE, 'bg-sl-card-bg', change.undone && 'opacity-60']"
            data-test="change"
          >
            <div class="flex items-center gap-2">
              <p :class="BYLINE">
                {{ changeByline(change) }}
                <span class="font-normal text-sl-muted">· {{ timeAgo(change.created_at) }}</span>
              </p>
              <span v-if="change.undone" class="shrink-0 text-[0.625rem] text-sl-faint">Undone</span>
              <button
                v-else
                type="button"
                :class="[
                  'iw-press shrink-0 text-[0.6875rem] font-semibold text-sl-muted rounded-full hover:text-sl-text disabled:opacity-50 disabled:cursor-not-allowed',
                  '[transition:color_var(--iw-dur-2)_var(--iw-ease-out)] motion-reduce:[transition:none]',
                  FOCUS,
                ]"
                :disabled="undoing === change.id"
                @click="undo(change.id)"
              >
                Undo
              </button>
            </div>
            <p
              v-for="(line, i) in change.lines.map(describeLine)"
              :key="i"
              :class="[DIFF, line.gone ? 'text-sl-muted' : 'text-sl-text']"
            >
              <span
                :class="[DIFF_MARK, line.mark === '+' ? 'text-sl-ok' : line.mark === '~' ? 'text-sl-cool' : 'text-sl-muted']"
                aria-hidden="true"
              >{{ line.mark }}</span>
              <span
                :class="line.gone
                  ? 'line-through decoration-[color:color-mix(in_srgb,var(--sl-muted)_60%,transparent)]'
                  : change.undone && 'line-through'"
              >{{ line.text }}</span>
            </p>
          </li>
        </ul>
      </template>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { useAgentStore } from '../../../stores/agentStore'
import type { ProjectMemoryEntry, ProjectMemoryFolderId } from '../../../types/services'
import { changeByline, describeLine, freshPaths, memoryCount, timeAgo } from '../../../utils/projectMemory'

const store = useAgentStore()

/* Spotlight's own ring, stated at the call site. */
const FOCUS = 'focus-visible:[outline:2px_solid_var(--sl-focus)] focus-visible:[outline-offset:3px]'

const QUIET_BTN = [
  'iw-press inline-flex items-center gap-1.5 shrink-0 py-[0.3125rem] px-3 rounded-full border border-sl-line',
  'text-sl-muted text-[0.75rem] font-semibold hover:border-sl-line-strong hover:text-sl-text',
  'disabled:opacity-50 disabled:cursor-not-allowed',
  '[transition:border-color_var(--iw-dur-2)_var(--iw-ease-out),color_var(--iw-dur-2)_var(--iw-ease-out)] motion-reduce:[transition:none]',
  FOCUS,
]
const SMALL_BTN = [...QUIET_BTN, '!py-[0.1875rem] !px-2.5 !text-[0.6875rem]']
/* The view's one lit button: only one form is open at a time. */
const LIT_BTN = [
  'iw-press py-[0.3125rem] px-3.5 rounded-full bg-sl-grad text-sl-on-accent text-[0.75rem] font-semibold [box-shadow:var(--sl-btn-shadow)] disabled:opacity-50 disabled:cursor-not-allowed',
  FOCUS,
]
const FORM_BUTTONS = 'flex items-center justify-end gap-2'

/* Section heads: the workspace's label convention — label, count, then a
   hairline running to the edge. */
const HEAD = 'flex items-center gap-1.5 px-1 pb-0'
const HEAD_LABEL = 'text-[0.8125rem] font-semibold text-sl-muted'
const HEAD_RULE = 'flex-1 h-px bg-[linear-gradient(90deg,var(--sl-line-strong)_0%,transparent_100%)]'
const COUNT = 'text-[0.5625rem] font-semibold tabular-nums px-1 rounded bg-sl-chip-bg text-sl-muted leading-[0.9375rem]'

/* A memory's title row, with its diamond tick (::before). Plain text only. */
const ROW = [
  'relative flex items-start gap-2 w-full text-left py-1 pr-1.5 pl-[1.125rem] rounded-lg text-[0.78125rem] leading-[1.5] [overflow-wrap:anywhere]',
  '[transition:background-color_var(--iw-dur-3)_var(--iw-ease-out)] motion-reduce:[transition:none]',
  "before:content-[''] before:absolute before:left-[0.4375rem] before:top-[0.6875rem] before:w-[0.3125rem] before:h-[0.3125rem] before:[transform:rotate(45deg)]",
  FOCUS,
]

/* One border that deepens on hover and focus, never a ring — a text field
   takes no focus ring, whatever the page's :focus-visible says. */
const FIELD = [
  'w-full py-2 px-3 border border-sl-line rounded-[0.625rem] bg-sl-card-bg text-sl-text text-[0.78125rem] max-md:text-base leading-[1.5]',
  '![outline:none] [transition:border-color_var(--iw-dur-2)_var(--iw-ease-out)] motion-reduce:[transition:none]',
  'hover:border-sl-line-strong focus:border-[color:color-mix(in_srgb,var(--sl-text)_45%,transparent)]',
]

/* Pending memories and recent changes */
const CHANGE = 'pt-[0.4375rem] px-2.5 pb-2 border border-sl-line rounded-xl'
const BYLINE = 'flex-1 min-w-0 truncate text-[0.6875rem] font-semibold text-sl-text'
const DIFF = 'flex gap-1.5 mt-[0.1875rem] text-[0.71875rem] leading-[1.45] [overflow-wrap:anywhere]'
const DIFF_MARK = 'shrink-0 w-2 font-semibold'

type Form =
  | { kind: 'summary' }
  | { kind: 'add'; folder: ProjectMemoryFolderId }
  | { kind: 'edit'; id: number }

const form = ref<Form | null>(null)
const draftTitle = ref('')
const draftBody = ref('')
const summaryField = ref<HTMLTextAreaElement | null>(null)
// Inside v-for, a template ref is an array.
const titleField = ref<HTMLInputElement | HTMLInputElement[] | null>(null)
const opened = ref<number | null>(null)
const saving = ref(false)
const busy = ref(false)
const undoing = ref<number | null>(null)
const error = ref('')

// What the user had seen before opening: memories saved since are marked.
const seenAtOpen = store.memorySeenVersion

onMounted(() => store.setMemoryViewing(true))
onBeforeUnmount(() => store.setMemoryViewing(false))

const memory = computed(() => store.memory)
const total = computed(() => memoryCount(memory.value))
const fresh = computed(() => freshPaths(memory.value, seenAtOpen))
const editingId = computed(() => (form.value?.kind === 'edit' ? form.value.id : null))

function addingTo(folder: ProjectMemoryFolderId): boolean {
  return form.value?.kind === 'add' && form.value.folder === folder
}

function failed(e: unknown, fallback: string) {
  const detail = (e as any)?.response?.data?.error
  error.value = typeof detail === 'string' ? detail : fallback
}

async function openForm(next: Form, title: string, body: string) {
  form.value = next
  draftTitle.value = title
  draftBody.value = body
  error.value = ''
  await nextTick()
  const field = next.kind === 'summary'
    ? summaryField.value
    : [titleField.value].flat().find(Boolean)
  field?.focus({ preventScroll: true })
}

function startSummary() {
  void openForm({ kind: 'summary' }, '', memory.value?.summary ?? '')
}

function startAdd(folder: ProjectMemoryFolderId) {
  void openForm({ kind: 'add', folder }, '', '')
}

function startEdit(entry: ProjectMemoryEntry) {
  void openForm({ kind: 'edit', id: entry.id }, entry.title, entry.body)
}

function closeForm() {
  form.value = null
  error.value = ''
}

function toggle(id: number) {
  opened.value = opened.value === id ? null : id
}

async function save() {
  const current = form.value
  if (!current || saving.value) return
  const title = draftTitle.value.trim()
  const body = draftBody.value.trim()
  if (current.kind !== 'summary' && !title) {
    error.value = 'Give the memory a title.'
    return
  }
  saving.value = true
  error.value = ''
  try {
    if (current.kind === 'summary') await store.saveMemorySummary(body)
    else if (current.kind === 'add') await store.addMemoryEntry({ folder: current.folder, title, body })
    else await store.editMemoryEntry(current.id, { title, body })
    form.value = null
  } catch (e) {
    failed(e, 'That did not save. Try again.')
  } finally {
    saving.value = false
  }
}

async function setKept(entry: ProjectMemoryEntry) {
  busy.value = true
  error.value = ''
  try {
    await store.editMemoryEntry(entry.id, { kept: !entry.kept })
  } catch (e) {
    failed(e, 'That did not save. Try again.')
  } finally {
    busy.value = false
  }
}

async function remove(entry: ProjectMemoryEntry) {
  busy.value = true
  error.value = ''
  try {
    await store.deleteMemoryEntry(entry.id)
    if (opened.value === entry.id) opened.value = null
  } catch (e) {
    failed(e, 'That did not remove it. Try again.')
  } finally {
    busy.value = false
  }
}

async function undo(changeId: number) {
  undoing.value = changeId
  error.value = ''
  try {
    await store.undoMemoryChange(changeId)
  } catch (e) {
    failed(e, 'That did not undo. Try again.')
  } finally {
    undoing.value = null
  }
}
</script>
