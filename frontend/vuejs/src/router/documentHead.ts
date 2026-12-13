const DEFAULT_TITLE = 'Imagi — The Open Source AI App Builder'
const DEFAULT_DESCRIPTION =
  'Imagi is an open-source AI app builder. Describe a website or web app and watch it get built, free. Bringing your own AI accounts and simple deploys are coming soon.'

function setMetaContent(selector: string, content: string): void {
  const el = document.querySelector<HTMLMetaElement>(selector)
  if (el) el.setAttribute('content', content)
}

export function applyRouteHead(
  meta: { title?: unknown; description?: unknown } = {},
  routeName?: unknown,
): void {
  if (typeof document === 'undefined') return

  let pageTitle = DEFAULT_TITLE
  if (routeName !== 'home' && typeof meta.title === 'string' && meta.title.trim()) {
    const cleanTitle = meta.title.trim().replace(/\s*[-—]\s*Imagi$/i, '')
    pageTitle = cleanTitle ? `${cleanTitle} — Imagi` : DEFAULT_TITLE
  }

  const description =
    typeof meta.description === 'string' && meta.description.trim()
      ? meta.description.trim()
      : DEFAULT_DESCRIPTION

  document.title = pageTitle
  setMetaContent('meta[name="description"]', description)
  setMetaContent('meta[property="og:title"]', pageTitle)
  setMetaContent('meta[property="og:description"]', description)
  setMetaContent('meta[name="twitter:title"]', pageTitle)
  setMetaContent('meta[name="twitter:description"]', description)
}
