/**
 * starterLook.ts — "How does it look?", the create form's last step: one box
 * where people describe the look in their own words, and what those words make.
 *
 * `readLook` listens for a feeling, colours, light or dark, corners and a few
 * well-known apps, and turns them into a look the preview can draw as they
 * type. It matches words, with no AI call, so it is instant but only knows
 * common ones. The build reads the whole text itself: `composeDesignPreferences`
 * sends the words first, then the look the person saw.
 */

export interface DesignStyle {
  id: string
  label: string
  /** What the style means for the build: shapes, spacing, type. */
  brief: string
  /** Fonts for the build to use. */
  fonts: string
  /** The preview's look for this style (StarterPreview.vue). */
  preview: {
    head: string
    body: string
    weight: number
    tracking: string
    radius: number
    buttonRadius: number
    hero: 'left' | 'center'
    card: 'line' | 'none' | 'shadow' | 'fill' | 'offset'
    titleSize: number
    eyebrow?: string
  }
}

export const STYLES: readonly DesignStyle[] = [
  {
    id: 'professional',
    label: 'Professional',
    brief: 'clear structure, calm colour, businesslike and trustworthy, softly rounded corners',
    fonts: 'a clean modern sans-serif throughout (such as Inter or Hanken Grotesk)',
    preview: { head: "'Hanken Grotesk', system-ui, sans-serif", body: "'Hanken Grotesk', system-ui, sans-serif", weight: 700, tracking: '-0.02em', radius: 10, buttonRadius: 8, hero: 'left', card: 'line', titleSize: 44 },
  },
  {
    id: 'minimal',
    label: 'Minimal',
    brief: 'lots of white space, restrained colour, thin rules instead of boxes, nearly square corners',
    fonts: 'a light, neutral sans-serif (such as Instrument Sans or Inter)',
    preview: { head: "'Instrument Sans', system-ui, sans-serif", body: "'Instrument Sans', system-ui, sans-serif", weight: 500, tracking: '-0.03em', radius: 4, buttonRadius: 4, hero: 'left', card: 'none', titleSize: 46 },
  },
  {
    id: 'friendly',
    label: 'Friendly',
    brief: 'soft rounded corners, pill buttons, gentle shadows, centred welcoming headings',
    fonts: 'a rounded sans-serif (such as Nunito or Quicksand)',
    preview: { head: "'Nunito', ui-rounded, system-ui, sans-serif", body: "'Nunito', ui-rounded, system-ui, sans-serif", weight: 800, tracking: '-0.01em', radius: 18, buttonRadius: 999, hero: 'center', card: 'shadow', titleSize: 44 },
  },
  {
    id: 'bold',
    label: 'Bold',
    brief: 'big heavy headings, strong contrast, blocks of solid colour, sharp corners',
    fonts: 'a heavy display sans-serif for headings (such as Bricolage Grotesque or Archivo Black) with a plain sans-serif for body text',
    preview: { head: "'Bricolage Grotesque', system-ui, sans-serif", body: "'Hanken Grotesk', system-ui, sans-serif", weight: 800, tracking: '-0.045em', radius: 3, buttonRadius: 3, hero: 'left', card: 'fill', titleSize: 54 },
  },
  {
    id: 'elegant',
    label: 'Elegant',
    brief: 'refined and understated, generous spacing, hairline borders, square corners, small letter-spaced labels',
    fonts: 'serif headings (such as Fraunces or Playfair Display) with a clean sans-serif for body text',
    preview: { head: "'Fraunces', Georgia, serif", body: "'Instrument Sans', system-ui, sans-serif", weight: 500, tracking: '-0.01em', radius: 0, buttonRadius: 0, hero: 'center', card: 'line', titleSize: 46, eyebrow: 'Welcome' },
  },
  {
    id: 'playful',
    label: 'Playful',
    brief: 'bright colour, very rounded shapes, pill buttons, cards in tinted colours, a little fun in the details',
    fonts: 'a friendly rounded display font for headings (such as Fredoka) with a rounded sans-serif for body text (such as Nunito)',
    preview: { head: "'Fredoka', ui-rounded, system-ui, sans-serif", body: "'Nunito', ui-rounded, system-ui, sans-serif", weight: 600, tracking: '0', radius: 22, buttonRadius: 999, hero: 'center', card: 'fill', titleSize: 46 },
  },
  {
    id: 'colourful',
    label: 'Colourful',
    brief: 'rich colour, a gradient hero from the primary to the accent colour, pill buttons, confident and lively',
    fonts: 'a bold modern sans-serif for headings (such as Bricolage Grotesque or Plus Jakarta Sans) with a plain sans-serif for body text',
    preview: { head: "'Bricolage Grotesque', system-ui, sans-serif", body: "'Hanken Grotesk', system-ui, sans-serif", weight: 700, tracking: '-0.03em', radius: 16, buttonRadius: 999, hero: 'left', card: 'shadow', titleSize: 42 },
  },
  {
    id: 'retro',
    label: 'Retro',
    brief: 'a vintage feel, thick dark outlines with hard offset shadows on cards and buttons',
    fonts: 'a classic display serif for headings (such as DM Serif Display) with a monospace or typewriter face for body text (such as Space Mono)',
    preview: { head: "'DM Serif Display', Georgia, serif", body: "'Space Mono', ui-monospace, monospace", weight: 400, tracking: '-0.01em', radius: 6, buttonRadius: 6, hero: 'left', card: 'offset', titleSize: 46 },
  },
  {
    id: 'techy',
    label: 'Techy',
    brief: 'sharp and precise, a faint grid in the background, small monospace labels, crisp thin borders',
    fonts: 'a geometric sans-serif (such as Sora or Geist) with a monospace face for small labels (such as JetBrains Mono)',
    preview: { head: "'Sora', system-ui, sans-serif", body: "'Sora', system-ui, sans-serif", weight: 600, tracking: '-0.035em', radius: 8, buttonRadius: 6, hero: 'left', card: 'line', titleSize: 42, eyebrow: 'Now live' },
  },
]

export interface ColourScheme {
  /** A dark scheme makes the whole app dark. */
  dark?: boolean
  background: string
  surface: string
  text: string
  primary: string
  accent: string
}

export interface StarterLook {
  style: DesignStyle | null
  scheme: ColourScheme | null
  /** Corners they asked for, over the style's own. */
  corners: 'round' | 'square' | null
}

// --- Colour helpers --------------------------------------------------------

type Triple = [number, number, number]

const hexToRgb = (hex: string): Triple => {
  const n = parseInt(hex.replace('#', ''), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

const mapTriple = ([a, b, c]: Triple, f: (v: number) => number): Triple => [f(a), f(b), f(c)]

/** Relative luminance, 0 (black) to 1 (white). */
export const luminance = (hex: string): number => {
  const [r, g, b] = mapTriple(hexToRgb(hex), (v) => {
    const c = v / 255
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

/** Ink that reads on a filled button of this colour. */
export const inkOn = (hex: string): string => (luminance(hex) > 0.42 ? '#111318' : '#FFFFFF')

const hexToHsl = (hex: string): Triple => {
  const [r, g, b] = mapTriple(hexToRgb(hex), (v) => v / 255)
  const max = Math.max(r, g, b)
  const min = Math.min(r, g, b)
  const l = (max + min) / 2
  let h = 0
  let s = 0
  if (max !== min) {
    const d = max - min
    s = l > 0.5 ? d / (2 - max - min) : d / (max + min)
    if (max === r) h = (g - b) / d + (g < b ? 6 : 0)
    else if (max === g) h = (b - r) / d + 2
    else h = (r - g) / d + 4
    h *= 60
  }
  return [h, s * 100, l * 100]
}

const hslToHex = (h: number, s: number, l: number): string => {
  const sat = s / 100
  const light = l / 100
  const a = sat * Math.min(light, 1 - light)
  const f = (n: number) => {
    const k = (n + h / 30) % 12
    return light - a * Math.max(-1, Math.min(k - 3, 9 - k, 1))
  }
  return `#${[f(0), f(8), f(4)].map((x) => Math.round(x * 255).toString(16).padStart(2, '0')).join('')}`.toUpperCase()
}

/** A whole scheme built around one colour: pages and ink take a little of it. */
export const buildScheme = (
  { primary, accent, cream, dark }: { primary: string; accent?: string; cream?: boolean; dark?: boolean },
): ColourScheme => {
  const [h, s, l] = hexToHsl(primary)
  const grey = s < 8
  const second = accent ?? (grey ? '#A3A3A3' : hslToHex((h + 35) % 360, Math.min(Math.max(s, 55), 80), 62))
  if (dark) {
    return {
      dark: true,
      background: hslToHex(h, grey ? 0 : Math.min(s, 26), 7),
      surface: hslToHex(h, grey ? 0 : Math.min(s, 24), 12),
      text: hslToHex(h, grey ? 0 : 30, 94),
      // Lifted, so it reads on a dark page.
      primary: grey ? '#F1F1F1' : hslToHex(h, Math.min(Math.max(s, 50), 85), Math.max(l, 64)),
      accent: second,
    }
  }
  return {
    background: cream ? '#FAF4E6' : hslToHex(h, grey ? 0 : Math.min(s, 40), 97),
    surface: cream ? '#FFFDF7' : '#FFFFFF',
    text: hslToHex(h, grey ? 0 : Math.min(s, 35), 12),
    primary: primary.toUpperCase(),
    accent: second,
  }
}

// --- Reading the words -------------------------------------------------------

// What people call each style. Each entry is a regular expression, matched as
// whole words in lower case.
const STYLE_WORDS: Record<string, string> = {
  professional: 'professional|business(?:like)?|corporate|trust\\w*|calm|clear|bank\\w*|law|finance|financial|serious|reliable|classic|polished',
  minimal: 'minimal\\w*|clean|simple|plain|white ?space|airy|sparse|uncluttered|understated|scandinavian|gallery|museum',
  friendly: 'friendly|warm|welcoming|cozy|cosy|soft|gentle|approachable|homely|bakery|cafe|neighbou?rhood|family|handmade',
  bold: 'bold|loud|strong|big|heavy|confident|punchy|sport\\w*|gym|high contrast',
  elegant: 'elegant|luxur\\w+|premium|refined|sophisticated|quiet|spa|fashion|jewell?ery|wedding|boutique|hotel|serif|editorial|magazine',
  playful: 'playful|fun|kids?|children|toys?|silly|whimsical|cartoon\\w*|cute|happy|cheerful|bubbly',
  colourful: 'colou?rful|vibrant|bright|lively|energetic|gradients?|festival',
  retro: 'retro|vintage|old.school|diner|arcade|(?:19)?[5-9]0s|nostalgic|typewriter',
  techy: 'tech\\w*|modern|futuristic|developers?|code|sharp|sleek|space|sci.fi|cyber\\w*',
}

// What people call each colour, its hex, and the second colour it comes with.
// The more exact names come first, so "navy" isn't read as any blue.
const COLOURS: readonly [words: string, primary: string, accent: string][] = [
  ['navy(?: blue)?|dark blue|midnight blue', '#1E3A6E', '#7FA6E0'],
  ['light blue|sky(?: blue)?|baby blue|pale blue', '#1F7FC4', '#8FD0F5'],
  ['blue|ocean|cobalt|cool colou?r', '#1E4FD8', '#38BDF8'],
  ['teal|turquoise|aqua', '#0F766E', '#5EC4B6'],
  ['light green|mint', '#2E8B67', '#A8DEC4'],
  ['green|forest|sage|emerald', '#1F5A40', '#8DBF96'],
  ['olive|khaki', '#66732A', '#D3C070'],
  ['gold(?:en)?|yellow|mustard|honey', '#B97A12', '#F2C14E'],
  ['red|crimson|scarlet|cherry', '#C4232F', '#F5A08A'],
  ['orange|sunset|coral|warm colou?r|warm tone', '#E1462F', '#F5A524'],
  ['earthy?|earth tone|brown|terracotta|rust|clay|coffee|wood(?:en)?|leather', '#9A4A2C', '#C9A66B'],
  ['pink|rose|blush|peach|pastel', '#D23C78', '#F9B4A0'],
  ['berry|burgundy|wine|magenta|plum', '#A3195B', '#C084FC'],
  ['purple|violet|lavender|lilac|indigo', '#6D3FD1', '#F19AC6'],
  ['black.and.white|monochrome|gr[ae]y(?:scale)?|neutral', '#111111', '#A3A3A3'],
]

// Apps people name when they say "like ...": the style each is known for, and
// colours for when they name none of their own.
const APPS: readonly { words: string; style: string; primary: string; dark?: boolean }[] = [
  { words: 'spotify', style: 'colourful', primary: '#1DB954', dark: true },
  { words: 'netflix', style: 'bold', primary: '#E50914', dark: true },
  { words: 'airbnb', style: 'friendly', primary: '#E0315A' },
  { words: 'duolingo', style: 'playful', primary: '#3C9A0A' },
  { words: 'stripe', style: 'techy', primary: '#635BFF' },
  { words: 'linear', style: 'techy', primary: '#5E6AD2', dark: true },
  { words: 'instagram', style: 'colourful', primary: '#C13584' },
  { words: 'notion|like apple|apple(?:.s)? (?:site|website|store)', style: 'minimal', primary: '#111111' },
  { words: 'nike', style: 'bold', primary: '#111111' },
]

// "Not", and the small words that can sit between it and what it turns down.
const NO = "(?:\\b(?:no|not|without|nothing|avoid|never|less)|n't)(?:\\s+(?:too|any|very|so|be|it|a|an|the|look|feel|want))*\\s+"

/** Where the words turn up, leaving out any the person turned down. */
const hits = (text: string, words: string): number[] =>
  [...text.matchAll(new RegExp(`(${NO})?\\b(?:${words})s?\\b`, 'g'))]
    .filter((m) => !m[1])
    .map((m) => m.index)

/** The first colour code in the words, as six digits, or null. */
const colourCode = (words: string): string | null => {
  const code = words.match(/#([0-9a-f]{6}|[0-9a-f]{3})(?![0-9a-z])/i)?.[1]
  if (!code) return null
  return `#${code.length === 3 ? [...code].map((c) => c + c).join('') : code}`.toUpperCase()
}

/** The look someone's words describe. Each part is null until a word says so. */
export function readLook(words: string): StarterLook {
  const text = words.toLowerCase().replace(/\u2019/g, "'").normalize('NFD').replace(/[\u0300-\u036f]/g, '')
  const has = (w: string) => hits(text, w).length > 0
  const app = APPS.find((a) => has(a.words))

  // The style with the most words wins, and the first said breaks a tie.
  const styleId = Object.entries(STYLE_WORDS)
    .map(([id, w]) => ({ id, at: hits(text, w) }))
    .filter((s) => s.at.length)
    .sort((a, b) => b.at.length - a.at.length || a.at[0]! - b.at[0]!)[0]?.id ?? app?.style

  // Colours in the order they were said, each word counted once.
  const taken = new Set<number>()
  const named = COLOURS.flatMap(([w, primary, accent]) =>
    [...text.matchAll(new RegExp(`(${NO})?\\b(?:${w})s?\\b`, 'g'))].flatMap((m) => {
      const end = m.index + m[0].length
      if (taken.has(end)) return []
      taken.add(end)
      return m[1] ? [] : [{ at: end, primary, accent }]
    }),
  ).sort((a, b) => a.at - b.at)
  const code = colourCode(words)
  const cream = has('cream|beige|ivory|off.white|sand')
  // "Dark blue" and "dark text" are about other things than a dark app.
  const dark = has('dark(?:er)?(?! (?:red|orange|yellow|gold|green|teal|blue|navy|purple|violet|pink|brown|gr[ae]y|wood|text|letter|ink))|night|midnight(?! blue)|moody|black background|black and (?!white)')
    || (Boolean(app?.dark) && !has('light(?! (?:blue|green))|white|cream'))

  const primary = code ?? named[0]?.primary ?? app?.primary ?? (dark || cream ? '#111111' : null)
  const second = code ? named[0]?.primary : named[1]?.primary ?? named[0]?.accent
  return {
    style: STYLES.find((s) => s.id === styleId) ?? null,
    scheme: primary ? buildScheme({ primary, accent: second, cream, dark }) : null,
    corners: has('round(?:ed)?|pill|curvy|curved|soft corner') ? 'round' : has('square|sharp corner|boxy|angular') ? 'square' : null,
  }
}

/** Whether the words say anything the preview can draw. */
export const lookIsSeen = (look: StarterLook): boolean => Boolean(look.style || look.scheme || look.corners)

/**
 * The look as the text the build reads: the person's words, which lead, then
 * the look their words made in the preview. Empty when nothing was written, so
 * the build picks a look itself.
 */
export function composeDesignPreferences(words: string): string {
  const text = words.trim()
  if (!text) return ''
  const { style, scheme, corners } = readLook(text)
  const seen: string[] = []
  if (style) seen.push(`Style: ${style.label} (${style.brief}).`, `Fonts: ${style.fonts}.`)
  if (corners) seen.push(`Corners: ${corners === 'round' ? 'well rounded' : 'square'}.`)
  if (scheme) {
    seen.push(
      `Colours: primary ${scheme.primary}, accent ${scheme.accent}, background ${scheme.background}, text ${scheme.text}.`,
      `Theme: ${scheme.dark ? 'dark' : 'light'} mode.`,
    )
  }
  if (!seen.length) return text
  return `${text}\n\nThe preview they saw while writing that. Where it differs from their words, follow their words:\n${seen.join('\n')}`
}
