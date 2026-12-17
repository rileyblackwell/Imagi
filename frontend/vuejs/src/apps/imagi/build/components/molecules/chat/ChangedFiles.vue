<template>
  <!-- What a reply changed in the person's app, named by the part of the app
       each file is ("Home page", "Booking form"), never by its path. The code
       itself stays folded away behind "Show code" on each row: most people
       building with Imagi never want to see it, and the ones who do can. -->
  <section v-if="rows.length" class="changed-files mt-2.5" aria-label="What changed">
    <p class="mb-1 text-[12px] font-medium text-sl-muted">What changed</p>
    <ul class="changed-files__list overflow-hidden rounded-[10px] border border-sl-line">
      <li
        v-for="(row, i) in rows"
        :key="row.key"
        :class="['changed-files__row', { 'border-t border-sl-line': i > 0 }]"
      >
        <div class="flex min-h-[34px] items-center gap-2 px-3 py-1.5 text-[13px]">
          <span class="changed-files__name truncate text-sl-text" :title="row.path">{{ row.name }}</span>
          <span v-if="row.tag" :class="['changed-files__tag shrink-0 text-[11px]', row.tagClass]">{{ row.tag }}</span>
          <button
            v-if="row.diff"
            type="button"
            class="changed-files__toggle ml-auto shrink-0 rounded-md px-1.5 py-0.5 text-[12px] text-sl-muted hover:text-sl-text focus-visible:outline focus-visible:outline-2"
            :aria-expanded="open.has(row.key)"
            @click="toggle(row.key)"
          >
            {{ open.has(row.key) ? 'Hide code' : 'Show code' }}
          </button>
        </div>
        <div v-if="row.diff && open.has(row.key)" class="changed-files__code border-t border-sl-line">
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
  updated: { label: 'Updated', cls: 'text-sl-faint' },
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
