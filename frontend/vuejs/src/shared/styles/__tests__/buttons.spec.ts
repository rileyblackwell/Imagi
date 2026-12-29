import { describe, it, expect } from 'vitest'
import { readFileSync, readdirSync } from 'node:fs'
import { resolve } from 'node:path'

// Imagi has six kinds of button, all drawn in shared/styles/buttons.css. A page
// may place a button (w-full, mt-3, ml-auto, max-md:hidden) but never redraw it.

const SRC = resolve(__dirname, '../../..')

const files = (readdirSync(SRC, { recursive: true, encoding: 'utf8' }) as string[])
  .map((f) => f.replaceAll('\\', '/'))
  .filter((f) => /\.(vue|css|ts)$/.test(f) && !f.includes('__tests__') && f !== 'shared/styles/buttons.css')

const read = (f: string) => readFileSync(resolve(SRC, f), 'utf8')

/** Button classes that used to be drawn page by page. */
const RETIRED =
  /\b(?:btn-primary|btn-outline|af-btn|pm-btn|docs-btn|ai-accounts__btn|ai-setup__btn|fm-panel__btn|iw-btn|outlineBtn|quietBtn)(?![\w])/g

/** Tailwind classes that would change how a button looks rather than where it sits. */
const REDRAW =
  /^(?:h|min-h|p|px|py|pl|pr|pt|pb|bg|rounded|border|shadow|font|leading|tracking|text-(?!left|center|right|start|end))(?:-|$)/

/** Every quoted class list that makes something a button. */
function buttonLists(text: string): string[][] {
  return [...text.matchAll(/["'`]([^"'`<>]*)["'`]/g)]
    .map((m) => m[1]!.split(/\s+/).filter(Boolean))
    .filter((names) => names.includes('btn'))
}

const base = (name: string) => name.split(/:(?![^[]*\])/).pop()!.replace(/^!/, '')

describe('One set of buttons', () => {
  it('has the six kinds, each defined once', () => {
    const css = read('shared/styles/buttons.css')
    for (const kind of ['.btn', '.btn--second', '.btn--quiet', '.btn--delete', '.btn--icon', '.switch']) {
      expect(css).toContain(`${kind} {`)
    }
  })

  it('gives Delete red words, Icon a thin circle and Switch a filled pill', () => {
    const css = read('shared/styles/buttons.css')
    const rule = (selector: string) => css.slice(css.indexOf(`${selector} {`)).split('}')[0]
    expect(rule('.btn--delete')).toContain('color: var(--sl-bad)')
    expect(rule('.btn--icon:not(.btn--fill)')).toContain('border-color: var(--sl-line-strong)')
    expect(rule('.btn--icon.btn--delete:not(.btn--fill):hover')).toContain('color: var(--sl-bad)')
    expect(rule(".switch > button:is([aria-pressed='true'], [aria-checked='true'], [aria-selected='true'])")).toContain(
      'background: var(--sl-text)'
    )
  })

  it('draws every button that starts with a bin as Delete, unless it is a quiet one', () => {
    const bins = files.flatMap((f) => read(f).split(/<button\b/).slice(1).map((b) => b.split('</button>')[0]!)).filter((b) => b.includes('fa-trash-can'))
    expect(bins.length).toBeGreaterThan(1)
    expect(bins.filter((b) => !/btn--delete|btn--quiet/.test(b))).toEqual([])
  })

  it('draws the Settings menus like a switch when they become a row', () => {
    expect(read('shared/styles/buttons.css')).toMatch(
      /@media \(max-width: 767\.98px\) \{[^@]*\.side-list :is\(\[aria-current='page'\], \[aria-selected='true'\]\) \{\s*background: var\(--sl-text\)/
    )
    expect(files.filter((f) => /\bside-list\b/.test(read(f))).sort()).toEqual([
      'apps/imagi/build/components/organisms/workspace/WorkspaceSettings.vue',
      'apps/settings/views/Settings.vue',
    ])
  })

  it('has no page drawing its own', () => {
    expect(files.length).toBeGreaterThan(100)
    expect(files.flatMap((f) => (read(f).match(RETIRED) ?? []).map((name) => `${f}: ${name}`))).toEqual([])
  })

  it('is only ever placed by a page, never restyled', () => {
    const lists = files.flatMap((f) => buttonLists(read(f)).map((names) => ({ f, names })))
    expect(lists.length).toBeGreaterThan(30)
    expect(
      lists.flatMap(({ f, names }) => names.filter((n) => REDRAW.test(base(n))).map((n) => `${f}: ${n}`))
    ).toEqual([])
  })
})
