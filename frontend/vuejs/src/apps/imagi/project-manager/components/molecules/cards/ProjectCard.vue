<!--
  ProjectCard.vue: one app in the grid on the projects page.

  A picture of the app's home page, then its name, what it is, and when it was
  last edited. The page draws the card itself, with its lit lower edge (.pm-item
  in styles/frame-projects.css).

  The card is a wrapper rather than one big link, because it holds two actions.
  The link stretches over the whole card with a pseudo-element, and the delete
  button sits above it, which keeps the whole card clickable without nesting a
  <button> inside an <a>.
-->
<template>
  <div v-if="project" class="row group relative">
    <ProjectPicture :project-id="project.id" />
    <div class="flex items-start gap-3 px-5 pb-[18px] pt-4">
      <!-- Stretched over the whole card (::after), so the picture and the words
           all open the project. -->
      <router-link
        :to="{ name: 'builder-workspace', params: { projectName: projectSlug(project) }}"
        class="row__link block min-w-0 flex-1 after:absolute after:inset-0 after:content-['']
          focus-visible:![outline:none] focus-visible:after:rounded-[19px] focus-visible:after:outline-offset-[-2px] focus-visible:after:[outline:2px_solid_var(--sl-focus)]"
        :title="`Open ${project.name}`"
      >
        <span
          class="row__name block overflow-hidden text-ellipsis whitespace-nowrap text-[15px] font-semibold leading-[1.35] tracking-[-0.005em] text-[color:var(--sl-text)]"
        >{{ project.name }}</span>
        <span
          v-if="project.description"
          class="row__desc mt-[2px] block overflow-hidden text-ellipsis whitespace-nowrap text-[13px] leading-[1.5] text-[color:var(--sl-muted)]"
        >{{ project.description }}</span>
        <span
          v-if="edited"
          class="row__when mt-[6px] block text-[13px] leading-[1.5] text-[color:var(--sl-muted)]"
        >{{ edited }}</span>
      </router-link>
      <!-- Quiet until the card is pointed at or tabbed to — deleting a business
           should never be the loudest thing in a list of them. Touch users never
           hover, so there it is always shown. -->
      <button
        type="button"
        class="row__delete btn btn--icon btn--delete btn--sm z-[1] opacity-0 group-hover:opacity-100 focus-visible:opacity-100 [@media(hover:none)]:opacity-100"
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
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { Project } from '@/apps/imagi/build/types/components'
import { projectSlug } from '@/apps/imagi/build/utils/slug'
import { editedLabel } from '../../../utils/editedLabel'
import ProjectPicture from './ProjectPicture.vue'

const props = defineProps<{
  project?: Project;
}>();

const emit = defineEmits<{
  (e: 'delete', project: Project): void;
}>();

const edited = computed(() => editedLabel(props.project?.updated_at))

function confirmDelete() {
  if (props.project) {
    emit('delete', props.project);
  }
}
</script>
