import type { Project } from '@/apps/imagi/build/types/components'

// A few at a time. Load more's own tile is the sixth in the grid, and six more
// keep the rows full at two and at three across.
export const FIRST_SHOWN = 5
export const MORE_SHOWN = 6

/** Most recently edited first; an app without a date goes last. */
export function mostRecentFirst(projects: Project[]): Project[] {
  const time = (project: Project) => (project.updated_at ? new Date(project.updated_at).getTime() : 0)
  return projects.filter(project => project && project.id).sort((a, b) => time(b) - time(a))
}
