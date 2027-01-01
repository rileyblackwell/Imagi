/**
 * projectBrief.ts — what the create form's answers become for the build: the
 * app's description, how it should run, and a name and idea carried over from
 * the home page. The look is in starterLook.ts.
 */

// The sample screen shows the founder's own words: the first sentence of what
// the app is, cut short so it stays a one-glance preview.
const PREVIEW_TEXT_MAX = 110
export const previewTextFor = (description: string | undefined): string => {
  const text = (description ?? '').trim()
  if (!text) return ''
  const first = text.match(/^.*?[.!?](\s|$)/)?.[0].trim() ?? text
  return first.length > PREVIEW_TEXT_MAX ? `${first.slice(0, PREVIEW_TEXT_MAX - 1).trimEnd()}…` : first
}

/** Enough of an opening to stand as the idea on its own. */
const IDEA_DESCRIPTION_MIN = 20

/**
 * An idea typed into the home page's prompt, sorted into the create form's
 * steps using only the person's own words: a name they gave ("called Little
 * Loaf"), the opening sentence as what it is, and everything after it as what
 * people can do in it. A one-sentence idea fills only the first.
 */
export function briefFromIdea(typed: string): { name: string; idea: string; actions: string } {
  const text = typed.trim()
  // Quoted, or a run of capitalised words; anything else is too easy to misread.
  const named = text.match(
    /\b(?:called|named)\s+(?:["“]([^"“”/\\\n]{1,60})["”]|([A-Z0-9][\w&'’-]*(?:[ ][A-Z0-9][\w&'’-]*)*))/,
  )
  const name = (named?.[1] ?? named?.[2] ?? '').trim()

  // A sentence ends at a new line, or at . ! ? before a capital ("e.g. shoes" doesn't).
  const ends = /\n+|[.!?]["”')]*\s+(?=["“'(]?[A-Z0-9])/g
  for (let end = ends.exec(text); end; end = ends.exec(text)) {
    const cut = end.index + end[0].length
    const idea = text.slice(0, cut).trim()
    if (idea.length >= IDEA_DESCRIPTION_MIN) {
      return { name, idea, actions: text.slice(cut).trim() }
    }
  }
  return { name, idea: text, actions: '' }
}

// --- What is your app? --------------------------------------------------------
//
// The app's functional requirements as three short questions: the idea and who
// it is for, what people do in it, and what it keeps track of. Sent together as
// `description`, which the first build plans every page and the backend from.

export interface AppBasics {
  idea: string
  actions: string
  records: string
}

export const emptyBasics = (): AppBasics => ({ idea: '', actions: '', records: '' })

/** The idea first, so the app's one-line summary elsewhere starts with it. */
export function composeDescription(basics: AppBasics): string {
  const sections = [
    basics.idea.trim(),
    basics.actions.trim() && `What people can do:\n${basics.actions.trim()}`,
    basics.records.trim() && `What it keeps track of:\n${basics.records.trim()}`,
  ]
  return sections.filter(Boolean).join('\n\n')
}

// --- How should it run? ------------------------------------------------------
//
// The step before the look asks for the app's non-functional requirements (the
// load it should expect, how quick it must be, when it peaks) in words anyone
// can answer. Each question is one tap and starts on "Not sure". The answers
// are sent as plain text in `app_details`.

export interface RunOption {
  id: string
  label: string
  /** What the answer means for the build. */
  brief: string
}

export interface RunQuestion {
  id: 'people' | 'speed' | 'busy'
  label: string
  options: RunOption[]
}

export const NOT_SURE = ''

export const RUN_QUESTIONS: RunQuestion[] = [
  {
    id: 'people',
    label: 'How many people will use it?',
    options: [
      { id: 'me', label: 'Just me', brief: 'People using it: just the owner.' },
      // Orders of magnitude: dozens and hundreds ask the same of an app.
      { id: 'hundreds', label: 'Hundreds', brief: 'People using it: hundreds.' },
      { id: 'millions', label: 'Millions', brief: 'People using it: up to millions.' },
    ],
  },
  {
    id: 'speed',
    label: 'How quickly should it update?',
    options: [
      { id: 'relaxed', label: 'A short wait is fine', brief: 'Speed: a short wait is fine.' },
      { id: 'quick', label: 'Quickly', brief: 'Speed: pages and actions should feel quick.' },
      { id: 'live', label: 'Live', brief: 'Speed: live, people see changes the moment they happen.' },
    ],
  },
  {
    id: 'busy',
    label: 'When will it be busy?',
    options: [
      { id: 'steady', label: 'About the same all day', brief: 'Busy times: steady use through the day.' },
      { id: 'rushes', label: 'In sudden rushes', brief: 'Busy times: sudden rushes, with many people at once.' },
    ],
  },
]

export type RunNeeds = Record<RunQuestion['id'], string>

export const emptyRunNeeds = (): RunNeeds => ({
  people: NOT_SURE, speed: NOT_SURE, busy: NOT_SURE,
})

/** How the app should run as the text the build reads, one line per answer.
 *  Empty when nothing was answered, so the build decides. */
export function composeRunNeeds(needs: RunNeeds): string {
  return RUN_QUESTIONS.flatMap(
    (q) => q.options.find((o) => o.id === needs[q.id])?.brief ?? [],
  ).join('\n')
}
