/**
 * Plain names for the files an agent changed.
 *
 * Imagi is for people who have never opened a code editor, so a changed file
 * is named by the part of their app it is ("Home page", "Booking form",
 * "Saved data"), never by its path. The path is still kept by the caller for
 * a tooltip and for telling two files apart.
 */

/** Spaced, sentence-case words from a CamelCase or snake/kebab name. */
export function humanize(stem: string): string {
  const words = stem
    .replace(/([a-z0-9])([A-Z])/g, '$1 $2')
    .replace(/([A-Z]+)([A-Z][a-z])/g, '$1 $2')
    .replace(/[_\-.]+/g, ' ')
    .trim()
    .toLowerCase()
  return words ? words.charAt(0).toUpperCase() + words.slice(1) : ''
}

const BACKEND_FILES: Record<string, string> = {
  'models.py': 'Saved data',
  'views.py': 'Server',
  'serializers.py': 'Data sent to pages',
  'urls.py': 'Server addresses',
  'admin.py': 'Admin panel',
  'settings.py': 'App settings',
  'apps.py': 'App settings',
  'forms.py': 'Server forms',
  'permissions.py': 'Who can do what',
}

const WHOLE_FILES: Record<string, string> = {
  'package.json': 'Add-ons list',
  'pipfile': 'Add-ons list',
  'requirements.txt': 'Add-ons list',
  'index.html': 'Web page shell',
  'app.tsx': 'App layout',
  'app.vue': 'App layout',
  'main.tsx': 'App start-up',
  'main.ts': 'App start-up',
}

/** The page a file is, as words ("home", "about us"), or null. */
export function pageWords(path: string): string | null {
  const file = path.split('/').filter(Boolean).pop() || ''
  const m = /^([A-Za-z][A-Za-z0-9]*?)(View|Page)?\.(?:vue|tsx|jsx)$/.exec(file)
  if (!m) return null
  if (!m[2] && !/\/(views|pages)\//.test(path)) return null
  return m[1]!.replace(/([a-z0-9])([A-Z])/g, '$1 $2').toLowerCase()
}

/** What part of the person's app a changed file is, in plain words. */
export function describeFile(path: string): string {
  const clean = path.replace(/\\/g, '/')
  const parts = clean.split('/').filter(Boolean)
  const file = parts[parts.length - 1] || clean
  const lower = file.toLowerCase()

  if (parts.includes('migrations')) return 'Database update'
  if (parts.includes('tests') || /^test_.*\.py$/.test(lower) || /\.(spec|test)\.[jt]sx?$/.test(lower)) return 'Checks'
  if (WHOLE_FILES[lower]) return WHOLE_FILES[lower]!
  if (lower.endsWith('.py') && BACKEND_FILES[lower]) return BACKEND_FILES[lower]!

  const page = pageWords(clean)
  if (page) return `${page.charAt(0).toUpperCase()}${page.slice(1)} page`

  const stem = file.replace(/\.[^.]+$/, '')
  if (/\.(css|scss|sass|less)$/.test(lower)) return stem === 'index' || stem === 'main' || stem === 'App' ? 'Styles' : `${humanize(stem)} styles`
  if (parts.includes('router') || /^router\.[jt]sx?$/.test(lower) || /^routes\.[jt]sx?$/.test(lower)) return 'Page links'
  if (parts.includes('stores') || parts.includes('store')) return `${humanize(stem.replace(/Store$/i, ''))} data`
  if (/\.(png|jpe?g|gif|svg|webp|ico)$/.test(lower)) return `${humanize(stem)} picture`

  // An index file is named for its folder: components/BookingForm/index.tsx.
  const named = stem === 'index' && parts.length > 1 ? parts[parts.length - 2]! : stem
  return humanize(named) || 'A file'
}
