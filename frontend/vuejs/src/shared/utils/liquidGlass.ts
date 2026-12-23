/**
 * Liquid glass — bends the page behind a glass surface near its edges, the way
 * a thick piece of glass does.
 *
 * It builds an SVG displacement filter for a rounded box and applies it through
 * `backdrop-filter`. The box is cut into four corners and four stretched edges,
 * so a change of size only moves the pieces: nothing is redrawn while the
 * surface animates.
 *
 * Only Chromium applies an SVG filter to a backdrop. Everywhere else this does
 * nothing, and the surface keeps the frosted blur its CSS gives it
 * (shared/styles/nav-glass.css).
 */

export interface GlassOptions {
  /** The surface's corner radius in px. 0 bends only the straight edges. */
  radius: number
  /** How far in from the edge the bend reaches, in px */
  rim?: number
  /** How far the page is pulled at the very edge, in px */
  pull?: number
  /** Colour fringe at the edge, as a share of the pull */
  split?: number
}

type Vector = [number, number]

const NS = 'http://www.w3.org/2000/svg'
let nextId = 0

export const canBendBackdrop = () =>
  typeof navigator !== 'undefined' && /Chrome\//.test(navigator.userAgent)

/** Full strength at the edge, easing to nothing at the end of the rim */
const bend = (t: number) => Math.pow(1 - Math.min(1, Math.max(0, t)), 2.3)

function svg(name: string, attrs: Record<string, string | number>, parent: Element) {
  const node = document.createElementNS(NS, name)
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, String(value))
  parent.append(node)
  return node
}

/** Paints a displacement map: red moves the page sideways, green up and down */
function paintMap(width: number, height: number, at: (x: number, y: number) => Vector) {
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d')
  if (!ctx) return ''
  const image = ctx.createImageData(width, height)
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const [dx, dy] = at(x + 0.5, y + 0.5)
      image.data.set([127.5 + 127 * dx, 127.5 + 127 * dy, 128, 255], (y * width + x) * 4)
    }
  }
  ctx.putImageData(image, 0, 0)
  return canvas.toDataURL()
}

/**
 * Bends the backdrop of `el`. Returns a function that undoes it.
 * The saturation comes from the element's --glass-saturate, and the blur is
 * lighter than the CSS fallback's so the bend can be seen.
 */
export function attachLiquidGlass(
  el: HTMLElement,
  { radius, rim = 24, pull = 24, split = 0.07 }: GlassOptions,
): () => void {
  if (!canBendBackdrop() || typeof ResizeObserver === 'undefined') return () => {}

  // A square surface still needs a piece for each edge
  const size = Math.max(radius, rim)
  const corner = (sx: 1 | -1, sy: 1 | -1) =>
    paintMap(size, size, (px, py) => {
      // Distances from the surface's own two edges at this corner
      const x = sx > 0 ? px : size - px
      const y = sy > 0 ? py : size - py
      if (x < radius && y < radius) {
        const dx = radius - x
        const dy = radius - y
        const length = Math.hypot(dx, dy) || 1
        const m = bend((radius - length) / rim)
        return [(sx * dx * m) / length, (sy * dy * m) / length]
      }
      return x < y ? [sx * bend(x / rim), 0] : [0, sy * bend(y / rim)]
    })
  const maps = [
    corner(1, 1),
    corner(-1, 1),
    corner(1, -1),
    corner(-1, -1),
    paintMap(1, size, (_, y) => [0, bend(y / rim)]),
    paintMap(1, size, (_, y) => [0, -bend((size - y) / rim)]),
    paintMap(size, 1, (x) => [bend(x / rim), 0]),
    paintMap(size, 1, (x) => [-bend((size - x) / rim), 0]),
  ]
  if (maps.some((map) => !map)) return () => {}

  const root = svg('svg', { width: 0, height: 0, 'aria-hidden': 'true', style: 'position:absolute' }, document.body)
  const id = `liquid-glass-${nextId++}`
  const filter = svg('filter', {
    id, filterUnits: 'userSpaceOnUse', x: 0, y: 0, width: 1, height: 1, 'color-interpolation-filters': 'sRGB',
  }, root)
  svg('feFlood', { 'flood-color': 'rgb(128,128,128)', result: 'still' }, filter)
  const pieces = maps.map((href, i) =>
    svg('feImage', { href, preserveAspectRatio: 'none', result: `piece${i}` }, filter),
  )
  const merge = svg('feMerge', { result: 'map' }, filter)
  svg('feMergeNode', { in: 'still' }, merge)
  maps.forEach((_, i) => svg('feMergeNode', { in: `piece${i}` }, merge))

  // Red, green and blue bend by slightly different amounts, like a prism's edge
  const channels = [
    '1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0',
    '0 0 0 0 0  0 1 0 0 0  0 0 0 0 0  0 0 0 1 0',
    '0 0 0 0 0  0 0 0 0 0  0 0 1 0 0  0 0 0 1 0',
  ]
  channels.forEach((values, i) => {
    svg('feDisplacementMap', {
      in: 'SourceGraphic', in2: 'map', scale: pull * 2 * (1 - i * split),
      xChannelSelector: 'R', yChannelSelector: 'G', result: `bent${i}`,
    }, filter)
    svg('feColorMatrix', { in: `bent${i}`, values, result: `channel${i}` }, filter)
  })
  svg('feBlend', { in: 'channel0', in2: 'channel1', mode: 'screen', result: 'two' }, filter)
  svg('feBlend', { in: 'two', in2: 'channel2', mode: 'screen' }, filter)

  const fit = () => {
    const w = el.offsetWidth
    const h = el.offsetHeight
    if (!w || !h) return
    filter.setAttribute('width', String(w))
    filter.setAttribute('height', String(h))
    const across = Math.max(1, w - 2 * size)
    const down = Math.max(1, h - 2 * size)
    const boxes = [
      [0, 0, size, size],
      [w - size, 0, size, size],
      [0, h - size, size, size],
      [w - size, h - size, size, size],
      [size, 0, across, size],
      [size, h - size, across, size],
      [0, size, size, down],
      [w - size, size, size, down],
    ]
    pieces.forEach((piece, i) => {
      ;['x', 'y', 'width', 'height'].forEach((name, j) => piece.setAttribute(name, String(boxes[i]?.[j])))
    })
  }

  const observer = new ResizeObserver(fit)
  observer.observe(el)
  fit()
  el.style.backdropFilter = `blur(var(--glass-blur-bent)) url(#${id}) saturate(var(--glass-saturate))`

  return () => {
    observer.disconnect()
    el.style.backdropFilter = ''
    root.remove()
  }
}
