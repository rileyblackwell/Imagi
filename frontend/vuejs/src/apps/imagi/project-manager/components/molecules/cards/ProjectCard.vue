<!--
  ProjectCard.vue — one project in the list.

  A numbered row in the projects panel (Frame look, the page's
  styles/frame-projects.css draws the hairlines between rows): the library
  reads as one list of businesses, most recently worked on first. The row
  takes the panel's tint on hover; no lit name or arrow.

  The row is a wrapper rather than one big link, because it holds two actions.
  The link stretches over the whole row with a pseudo-element, and the delete
  button sits above it — which keeps the whole row clickable without nesting a
  <button> inside an <a>.
-->
<template>
  <div
    v-if="project"
    class="row group relative flex items-center gap-4 px-4 py-[14px] [transition:background-color_0.18s_ease] hover:bg-[color:var(--sl-chip-bg)] max-[640px]:gap-3"
  >
    <span
      v-if="index"
      class="row__num grid h-9 w-9 flex-none place-items-center rounded-[10px] text-[13px] font-semibold tabular-nums text-[color:var(--day-ink)]"
      :style="{ background: tile }"
      aria-hidden="true"
    >{{ String(index).padStart(2, '0') }}</span>
    <!-- Stretched over the whole row (::after), so the name, the description
         and the space between them all open the project. -->
    <router-link
      :to="{ name: 'builder-workspace', params: { projectName: projectSlug(project) }}"
      class="row__link block min-w-0 flex-1 after:absolute after:inset-0 after:content-['']
        focus-visible:![outline:none] focus-visible:after:rounded-[0.25rem] focus-visible:after:outline-offset-[-2px] focus-visible:after:[outline:2px_solid_var(--sl-focus)]"
      :title="`Open ${project.name}`"
    >
      <span
        class="row__name block overflow-hidden text-ellipsis whitespace-nowrap text-[15px] font-semibold leading-[1.35] tracking-[-0.005em] text-[color:var(--sl-text)]"
      >{{ project.name }}</span>
      <span
        v-if="project.description"
        class="row__desc mt-[2px] block overflow-hidden text-ellipsis whitespace-nowrap text-[13px] leading-[1.5] text-[color:var(--sl-muted)]"
      >{{ project.description }}</span>
    </router-link>
    <span
      v-if="updated"
      class="row__when min-w-[7rem] flex-none whitespace-nowrap text-right text-[13px] text-[color:var(--sl-muted)] max-[640px]:hidden"
    >{{ updated }}</span>
    <!-- Quiet until the row is pointed at or tabbed to — deleting a business
         should never be the loudest thing in a list of them. Touch users never
         hover, so there it is always shown. -->
    <button
      type="button"
      class="row__delete relative z-[1] inline-flex h-8 w-8 flex-none items-center justify-center rounded-full text-[color:var(--sl-muted)] opacity-0
        [transition:opacity_0.18s_ease,color_0.18s_ease,background_0.18s_ease] hover:bg-[color:var(--sl-chip-bg)] hover:text-sl-bad group-hover:opacity-100
        focus-visible:opacity-100 focus-visible:!outline-sl-focus focus-visible:!outline-offset-2 [@media(hover:none)]:opacity-100"
      :aria-label="`Delete ${project.name}`"
      @click="confirmDelete"
    >
      <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M3 6h18" />
        <path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2" />
        <path d="M19 6v14a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V6" />
        <path d="M10 11v6M14 11v6" />
      </svg>
    </button>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { Project } from '@/apps/imagi/build/types/components'
import { projectSlug } from '@/apps/imagi/build/utils/slug'
import { updatedLabel } from '../../../utils/updatedLabel'

const props = defineProps<{
  project?: Project;
  /** Position in the list, shown as 01, 02, … */
  index?: number;
}>();

const emit = defineEmits<{
  (e: 'delete', project: Project): void;
}>();

/** Each row's number sits on one of the homepage's paintings, in turn. */
const PAINTINGS = ['dawn', 'sky', 'peach', 'lilac']
const tile = computed(() => `var(--fm-art-${PAINTINGS[((props.index ?? 1) - 1) % PAINTINGS.length]})`)

const updated = computed(() => updatedLabel(props.project?.updated_at))

function confirmDelete() {
  if (props.project) {
    emit('delete', props.project);
  }
}
</script>
