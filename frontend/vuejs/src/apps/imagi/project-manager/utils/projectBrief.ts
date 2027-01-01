/**
 * projectBrief.ts — what the create form's answers become for the build: how
 * the app should run, and a name and idea carried over from the home page. The look is in starterLook.ts.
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

/**
 * An idea typed into the home page's prompt, as the create form's first two
 * answers, using only the person's own words: a name they gave ("called Little
 * Loaf"), and the whole idea as what the app is.
 */
export function briefFromIdea(typed: string): { name: string; description: string } {
  const text = typed.trim()
  // Quoted, or a run of capitalised words; anything else is too easy to misread.
  const named = text.match(
    /\b(?:called|named)\s+(?:["“]([^"“”/\\\n]{1,60})["”]|([A-Z0-9][\w&'’-]*(?:[ ][A-Z0-9][\w&'’-]*)*))/,
  )
  return { name: (named?.[1] ?? named?.[2] ?? '').trim(), description: text }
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
