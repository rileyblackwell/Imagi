<template>
  <!-- What a reply changed in the person's app, named by the part of the app
       each file is ("Home page", "Booking form"), never by its path. The code
       itself stays folded away behind "Show code" on each row: most people
       building with Imagi never want to see it, and the ones who do can. -->
  <section v-if="rows.length" class="changed-files" aria-label="What changed">
    <ul class="changed-files__list overflow-hidden rounded-[20px] border border-[color:var(--fm-panel-line)] py-1.5">
      <li
        v-for="row in rows"
        :key="row.key"
        class="changed-files__row"
      >
        <div class="flex min-h-[42px] items-center gap-2 pl-[18px] pr-3 text-[14px] leading-[1.4]">
          <span class="changed-files__name min-w-0 flex-1 truncate text-sl-text" :title="row.path">{{ row.name }}</span>
          <span v-if="row.tag" :class="['changed-files__tag shrink-0 text-[13px]', row.tagClass]">{{ row.tag }}</span>
          <button
            v-if="row.diff"
            type="button"
            class="changed-files__toggle grid h-7 w-7 shrink-0 place-items-center rounded-full text-sl-muted hover:bg-sl-chip-bg hover:text-sl-text focus-visible:shadow-iw-focus focus-visible:![outline:none]"
            :title="open.has(row.key) ? 'Hide code' : 'Show code'"
            :aria-expanded="open.has(row.key)"
            @click="toggle(row.key)"
          >
            <span class="sr-only">{{ open.has(row.key) ? 'Hide code' : 'Show code' }}</span>
            <i
              class="fas fa-chevron-down text-[10px] [transition:transform_var(--iw-dur-3)_var(--iw-ease-out)]"
              :class="{ 'rotate-180': open.has(row.key) }"
              aria-hidden="true"
            ></i>
          </button>
        </div>
        <div v-if="row.diff && open.has(row.key)" class="changed-files__code border-y border-[color:var(--fm-panel-line)] my-1.5 [li:last-child_&]:mb-0 [li:last-child_&]:border-b-0">
          <pre class="max-h-[320px] overflow-auto px-3 py-2 font-mono text-[11.5px] leading-[1.55]"><span
              v-for="(line, n) in row.lines"
              :key="n"
              :class="['block whitespace-pre', lineClass(line)]"
            >{{ line || ' ' }}</span></pre>
          <p v-if="row.truncated" class="changed-files__cut px-3 pb-2 text-[11.5px] text-sl-faint">
            This change was long, so only the start is shown.
          </p>
        </div>
      </li>
    </ul>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import type { FileChange } from '@/apps/imagi/build/types/services'
import { describeFile } from '@/apps/imagi/build/utils/fileNames'

const props = defineProps<{
  /** The changes with their code, from replies saved since code was kept. */
  changes?: FileChange[]
  /** Paths alone, from older replies: listed by name with no code to show. */
  paths?: string[]
}>()

const TAGS: Record<FileChange['change'], { label: string; cls: string }> = {
  added: { label: 'New', cls: 'text-sl-ok' },
  updated: { label: 'Updated', cls: 'text-sl-muted' },
  removed: { label: 'Removed', cls: 'text-sl-bad' },
}

const rows = computed(() => {
  if (props.changes?.length) {
    return props.changes.map(c => ({
      key: c.path,
      path: c.path,
      name: describeFile(c.path),
      tag: TAGS[c.change]?.label ?? '',
      tagClass: TAGS[c.change]?.cls ?? '',
      diff: c.diff || '',
      lines: (c.diff || '').replace(/\n$/, '').split('\n'),
      truncated: !!c.truncated,
    }))
  }
  return (props.paths || []).map(p => ({
    key: p,
    path: p,
    name: describeFile(p),
    tag: '',
    tagClass: '',
    diff: '',
    lines: [] as string[],
    truncated: false,
  }))
})

const open = ref(new Set<string>())
function toggle(key: string) {
  const next = new Set(open.value)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  open.value = next
}

function lineClass(line: string): string {
  if (line.startsWith('@@')) return 'text-sl-faint'
  if (line.startsWith('+')) return 'changed-files__add text-sl-ok'
  if (line.startsWith('-')) return 'changed-files__del text-sl-bad'
  return 'text-sl-muted'
}
</script>

<style scoped>
.changed-files__add {
  background: color-mix(in srgb, var(--sl-ok) 10%, transparent);
}
.changed-files__del {
  background: color-mix(in srgb, var(--sl-bad) 10%, transparent);
}
</style>
