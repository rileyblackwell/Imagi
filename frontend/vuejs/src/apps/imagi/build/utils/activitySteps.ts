/**
 * A run's tool calls, folded into the few steps a person would name.
 *
 * A thread makes dozens of small calls: it reads a file, searches, reads two
 * more, plans, reads again. Listed one by one that is "Looked at your
 * project, Looked at your home page, Planned out the work, Looked at your
 * project" — true, and a wall of noise to someone who only wants to know
 * what happened to their app. This folds that into what a colleague would
 * say: "Planned the work", "Looked through your project", "Updated your home
 * and about pages", "Tried out your app in the preview".
 *
 * Calls fold by kind. Neighbours of the same kind become one step, and a
 * plan revised later in the run is not a new step (the plan checklist shows
 * the plan itself), so the looking either side of it reads as one stretch.
 */
import type { AgentActivityStep } from '../types/services'

export type ActivityKind = 'look' | 'plan' | 'change' | 'check' | 'web' | 'other'

export interface ActivityGroup {
  kind: ActivityKind
  /** What the step says, in the owner's words */
  label: string
  /** How many tool calls it stands for */
  count: number
}

const KIND_BY_TOOL: Record<string, ActivityKind> = {
  read_file: 'look',
  grep_files: 'look',
  glob_files: 'look',
  get_project_tree: 'look',
  list_project_files: 'look',
  explore_project: 'look',
  update_plan: 'plan',
  edit_file: 'change',
  update_file: 'change',
  create_file: 'change',
  delete_file: 'change',
  create_directory: 'change',
  delete_directory: 'change',
  create_app: 'change',
  browser: 'check',
  check_preview: 'check',
  server_logs: 'check',
  check_backend: 'check',
  web_search: 'web',
  web_search_call: 'web',
}

/** The coordinator's hand-offs: each already has its own card in the chat. */
export const HANDOFF_TOOLS = new Set(['dispatch_task', 'message_task', 'ask_user'])

export function kindOf(step: AgentActivityStep): ActivityKind {
  return KIND_BY_TOOL[step.name] ?? 'other'
}

/** "home", "home and about", "home, about and contact" */
function joinWords(words: string[]): string {
  if (words.length <= 1) return words[0] ?? ''
  return `${words.slice(0, -1).join(', ')} and ${words[words.length - 1]}`
}

function pagesOf(steps: AgentActivityStep[]): string[] {
  const seen: string[] = []
  for (const step of steps) {
    if (step.page && !seen.includes(step.page)) seen.push(step.page)
  }
  return seen
}

/** "your home page", "your home and about pages", or null past three pages */
function pagePhrase(pages: string[]): string | null {
  if (pages.length === 0 || pages.length > 3) return null
  return `your ${joinWords(pages)} ${pages.length === 1 ? 'page' : 'pages'}`
}

function lookLabel(steps: AgentActivityStep[]): string {
  if (steps.length === 1) return steps[0]!.label
  const pages = pagesOf(steps)
  // Only ever looking at one page is worth naming; anything wider is
  // looking through the project.
  if (pages.length === 1 && steps.every(step => step.page)) return `Looked at your ${pages[0]} page`
  return 'Looked through your project'
}

function changeLabel(steps: AgentActivityStep[]): string {
  if (steps.length === 1) return steps[0]!.label
  const pages = pagesOf(steps)
  const phrase = pagePhrase(pages)
  const onlyPages = steps.every(step => step.page)
  const allNew = steps.every(step => step.name === 'create_file' || step.name === 'create_directory')
  if (allNew) {
    if (phrase && onlyPages) return `Built ${phrase}`
    return 'Added new parts to your app'
  }
  if (phrase && onlyPages) return `Updated ${phrase}`
  if (phrase) return `Updated ${phrase} and other parts of your app`
  if (pages.length > 3) return `Updated ${pages.length} pages of your app`
  return 'Made changes to your app'
}

function checkLabel(steps: AgentActivityStep[]): string {
  if (steps.length === 1) return steps[0]!.label
  const preview = steps.filter(step => step.name === 'browser')
  const backend = steps.length - preview.length
  if (preview.length && backend) return 'Checked that your app works'
  if (backend) return "Checked your app's backend"
  // Every preview step was a look: say so; any click or typing was a try-out.
  if (preview.every(step => step.label === 'Looked at your app in the preview' || step.label === 'Opened a page in the preview')) {
    return 'Looked at your app in the preview'
  }
  return 'Tried out your app in the preview'
}

function labelFor(kind: ActivityKind, steps: AgentActivityStep[]): string {
  switch (kind) {
    case 'look': return lookLabel(steps)
    case 'plan': return 'Planned the work'
    case 'change': return changeLabel(steps)
    case 'check': return checkLabel(steps)
    case 'web': return steps.length === 1 ? steps[0]!.label : 'Looked a few things up online'
    default: return steps[0]!.label
  }
}

/**
 * Fold a run's steps into high-level ones, in the order they happened.
 *
 * `omit` drops tool calls shown elsewhere (the coordinator's hand-offs,
 * which each have their own card).
 */
export function groupActivity(
  steps: AgentActivityStep[],
  options: { omit?: Set<string> } = {},
): ActivityGroup[] {
  const runs: { kind: ActivityKind; steps: AgentActivityStep[] }[] = []
  let planned = false
  for (const step of steps) {
    if (options.omit?.has(step.name)) continue
    const kind = kindOf(step)
    if (kind === 'plan') {
      // One planning step per run: a revised plan is the same plan.
      if (planned) continue
      planned = true
    }
    const last = runs[runs.length - 1]
    // 'other' steps (a question, a hand-off) only fold into a run of the
    // very same step, so two different things never share one label.
    if (last && last.kind === kind && (kind !== 'other' || last.steps[0]!.label === step.label)) {
      last.steps.push(step)
    } else {
      runs.push({ kind, steps: [step] })
    }
  }
  return runs.map(run => ({ kind: run.kind, label: labelFor(run.kind, run.steps), count: run.steps.length }))
}
