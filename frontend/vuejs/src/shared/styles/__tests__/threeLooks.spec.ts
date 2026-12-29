import { describe, it, expect } from 'vitest'
import { readFileSync, readdirSync } from 'node:fs'
import { resolve, relative } from 'node:path'

// Imagi has three colour looks: black and white, the daylight paint and the
// blended line. Their values live in shared/styles, so outside it the only
// colours written out are black, white and greys.

const SRC = resolve(__dirname, '../../..')

// Colours that aren't Imagi's own: the look of the apps people make, and
// Google's logo.
const NOT_OURS = [
  'apps/imagi/project-manager/utils/projectBrief.ts',
  'apps/imagi/project-manager/components/molecules/brief/StarterPreview.vue',
  'apps/auth/components/molecules/buttons/GoogleSignInButton.vue',
]

const files = (readdirSync(SRC, { recursive: true, encoding: 'utf8' }) as string[])
  .map((f) => f.replaceAll('\\', '/'))
  .filter((f) => /\.(vue|css|ts)$/.test(f))
  .filter((f) => !f.includes('__tests__') && !f.startsWith('shared/styles/') && !NOT_OURS.includes(f))

const HEX = /#([0-9a-f]{3}|[0-9a-f]{6})(?![0-9a-z_-])/gi
const RGB = /rgba?\(\s*(\d+)[\s,_]+(\d+)[\s,_]+(\d+)/g
const PALETTE =
  /\b(?:bg|text|border|from|via|to|ring|fill|stroke|decoration|outline|shadow)-(?:red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose|slate|zinc|stone)-\d{2,3}\b/g

const isGrey = (r: number, g: number, b: number) => Math.max(r, g, b) - Math.min(r, g, b) <= 6

function strays(file: string): string[] {
  const text = readFileSync(resolve(SRC, file), 'utf8')
  const found = [...text.matchAll(PALETTE)].map((m) => m[0])
  for (const m of text.matchAll(HEX)) {
    const hex = m[1]!.length === 3 ? [...m[1]!].map((c) => c + c).join('') : m[1]!
    const [r, g, b] = [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16)) as [number, number, number]
    if (!isGrey(r, g, b)) found.push(m[0])
  }
  for (const m of text.matchAll(RGB)) {
    if (!isGrey(Number(m[1]), Number(m[2]), Number(m[3]))) found.push(m[0])
  }
  return found.map((colour) => `${relative(SRC, resolve(SRC, file))}: ${colour}`)
}

describe('Three colour looks', () => {
  it('writes no colour outside the shared styles', () => {
    expect(files.length).toBeGreaterThan(100)
    expect(files.flatMap(strays)).toEqual([])
  })

  it('draws the nav bar and the lit edge from the one daylight palette', () => {
    const read = (f: string) => readFileSync(resolve(SRC, 'shared/styles', f), 'utf8')
    for (const f of ['nav-glass.css', 'lit-edge.css']) {
      for (const colour of ['peach', 'lilac', 'gold']) expect(read(f)).toContain(`var(--day-${colour})`)
    }
  })
})
