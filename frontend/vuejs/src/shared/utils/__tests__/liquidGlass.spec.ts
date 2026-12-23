import { describe, it, expect, vi, afterEach } from 'vitest'
import { attachLiquidGlass } from '../liquidGlass'

/**
 * The bend is an extra: a browser that can't apply an SVG filter to a backdrop
 * keeps the frosted blur from the stylesheet, so nothing may be written there.
 */
describe('attachLiquidGlass', () => {
  afterEach(() => vi.restoreAllMocks())

  const userAgent = (value: string) => vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue(value)
  const withCanvas = () => {
    vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} })
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({
      createImageData: (w: number, h: number) => ({ data: new Uint8ClampedArray(w * h * 4) }),
      putImageData: () => {},
    } as never)
    vi.spyOn(HTMLCanvasElement.prototype, 'toDataURL').mockReturnValue('data:image/png;base64,AA==')
  }

  it('leaves the frosted fallback alone in Safari', () => {
    withCanvas()
    userAgent('Mozilla/5.0 (Macintosh) AppleWebKit/605.1.15 Version/18.0 Safari/605.1.15')
    const el = document.createElement('div')
    attachLiquidGlass(el, { radius: 30 })()
    expect(document.querySelector('filter')).toBeNull()
    expect(el.getAttribute('style')).toBeNull()
  })

  it('adds one filter in Chromium and takes it away again', () => {
    withCanvas()
    userAgent('Mozilla/5.0 Chrome/140.0.0.0 Safari/537.36')
    const detach = attachLiquidGlass(document.createElement('div'), { radius: 30 })
    expect(document.querySelectorAll('filter[id^="liquid-glass-"]')).toHaveLength(1)
    expect(document.querySelectorAll('feImage')).toHaveLength(8)
    detach()
    expect(document.querySelector('filter')).toBeNull()
  })
})
