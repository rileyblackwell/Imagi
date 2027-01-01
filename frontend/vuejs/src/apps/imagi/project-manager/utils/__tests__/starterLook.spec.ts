import { describe, it, expect } from 'vitest'
import { composeDesignPreferences, inkOn, lookIsSeen, luminance, readLook, STYLES } from '../starterLook'

const style = (words: string) => readLook(words).style?.id ?? null
const dark = (words: string) => Boolean(readLook(words).scheme?.dark)

describe('readLook', () => {
  it.each([
    ['Calm and trustworthy, like a good bank', 'professional'],
    ['Warm and friendly, like a neighbourhood bakery', 'friendly'],
    ['clean and simple, modern', 'minimal'],
    ['Big, bold type', 'bold'],
    ['a boutique hotel, elegant', 'elegant'],
    ['fun for kids', 'playful'],
    ['bright and colorful', 'colourful'],
    ['an old-school 70s diner', 'retro'],
    ['Sleek and futuristic', 'techy'],
    ['not too playful, elegant', 'elegant'],
    ["it shouldn't look corporate", null],
    ['soft like a café', 'friendly'],
    ['our logo is a fox', null],
  ])('hears the style in %j', (words, id) => {
    expect(style(words)).toBe(id)
  })

  it('takes the first colour as the main one and the next beside it', () => {
    const { scheme } = readLook('green buttons with a little pink')
    expect(scheme).toMatchObject({ primary: '#1F5A40', accent: '#D23C78' })
    expect(readLook('navy blue').scheme).toMatchObject({ primary: '#1E3A6E', accent: '#7FA6E0' })
    expect(readLook('soft greens').scheme?.primary).toBe('#1F5A40')
    expect(readLook('no green, just blue').scheme?.primary).toBe('#1E4FD8')
    expect(readLook('dark blue and white').scheme).toMatchObject({ primary: '#1E3A6E', accent: '#7FA6E0' })
  })

  it.each([
    ['our green is #1f8A4c.', '#1F8A4C'],
    ['#abc', '#AABBCC'],
    ['we are #1 in town', undefined],
    ['ticket #1234567', undefined],
  ])('takes an exact colour code from %j', (words, code) => {
    expect(readLook(words).scheme?.primary).toBe(code)
  })

  it('gives a page a cream background when asked', () => {
    expect(readLook('a cream background').scheme?.background).toBe('#FAF4E6')
  })

  it.each([
    ['Dark and sleek', true],
    ['a darker look', true],
    ['dark mode with dark blue', true],
    ['black and gold', true],
    ['dark blue and white', false],
    ['dark text on white', false],
    ['not too dark', false],
    ["don't want it dark", false],
    ['black and white', false],
  ])('hears whether the app is dark in %j: %s', (words, expected) => {
    expect(dark(words)).toBe(expected)
  })

  it('knows a few apps people name, but their own words come first', () => {
    expect(style('like Spotify')).toBe('colourful')
    expect(dark('like Spotify')).toBe(true)
    expect(dark('like Spotify but white')).toBe(false)
    expect(readLook('elegant, like Spotify, in purple')).toMatchObject({ style: { id: 'elegant' } })
    expect(style('I sell apple pies')).toBeNull()
    expect(style('like Apple')).toBe('minimal')
  })

  it('hears round and square corners', () => {
    expect(readLook('rounded buttons').corners).toBe('round')
    expect(readLook('square and boxy').corners).toBe('square')
  })

  it('says when the words hold nothing it can draw', () => {
    expect(lookIsSeen(readLook(''))).toBe(false)
    expect(lookIsSeen(readLook('our logo is a fox'))).toBe(false)
    expect(lookIsSeen(readLook('rounded'))).toBe(true)
  })

  it('keeps every colour readable, light and dark', () => {
    for (const colour of ['navy', 'sky', 'blue', 'teal', 'mint', 'green', 'olive', 'gold', 'red', 'orange', 'brown', 'pink', 'plum', 'purple', 'grey']) {
      const light = readLook(colour).scheme!
      const night = readLook(`${colour}, dark mode`).scheme!
      expect(luminance(light.background)).toBeGreaterThan(0.85)
      expect(luminance(light.text)).toBeLessThan(0.05)
      expect(luminance(night.background)).toBeLessThan(0.03)
      expect(luminance(night.text)).toBeGreaterThan(0.7)
      expect(luminance(night.primary)).toBeGreaterThan(0.15)
    }
    expect(inkOn('#111111')).toBe('#FFFFFF')
    expect(inkOn('#F2A541')).toBe('#111318')
  })
})

describe('composeDesignPreferences', () => {
  it('sends nothing when nothing was written', () => {
    expect(composeDesignPreferences('  ')).toBe('')
  })

  it('sends the words alone when the preview could draw none of them', () => {
    expect(composeDesignPreferences(' Our logo is a fox ')).toBe('Our logo is a fox')
  })

  it('sends the words first, then the look the person saw', () => {
    const friendly = STYLES.find((s) => s.id === 'friendly')!
    expect(composeDesignPreferences('Friendly and green, rounded buttons')).toBe(
      [
        'Friendly and green, rounded buttons',
        '',
        'The preview they saw while writing that. Where it differs from their words, follow their words:',
        `Style: Friendly (${friendly.brief}).`,
        `Fonts: ${friendly.fonts}.`,
        'Corners: well rounded.',
        'Colours: primary #1F5A40, accent #8DBF96, background #F4FAF8, text #142920.',
        'Theme: light mode.',
      ].join('\n'),
    )
  })
})
