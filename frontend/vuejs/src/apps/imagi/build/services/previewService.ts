import api from '@/shared/services/api'
import type { AppErrorDto } from './appErrorService'

/**
 * Client for the browser-based project preview.
 *
 * The backend runs the project's dev servers plus a headless Chromium on its
 * own host and exposes it through these endpoints: the workspace polls JPEG
 * frames and forwards input events, so the preview works the same whether
 * Imagi runs locally or in production.
 */

/** One user-input event forwarded to the remote browser page. */
export interface PreviewInputEvent {
  /** 'scroll' jumps the page to document offset `y` (the scrollbar thumb). */
  kind: 'mouse' | 'wheel' | 'scroll' | 'key'
  type?: 'mousePressed' | 'mouseReleased' | 'mouseMoved' | 'keyDown' | 'keyUp'
  x?: number
  y?: number
  button?: 'none' | 'left' | 'middle' | 'right'
  buttons?: number
  clickCount?: number
  deltaX?: number
  deltaY?: number
  key?: string
  code?: string
  text?: string
  keyCode?: number
  modifiers?: number
}

/** One recent uncaught JS error captured from the previewed page. */
export interface PreviewConsoleError {
  level: 'error'
  text: string
  /** ms epoch, on the previewed page's clock */
  ts: number
}

/** Where the previewed page is scrolled, in its CSS px, as of the frame it
 *  travels with. */
export interface PreviewScroll {
  x: number
  y: number
  /** Full scrollable size of the document. */
  width: number
  height: number
  viewport_width: number
  viewport_height: number
  /** The page's background colour (CSS rgb/rgba), or '' when unknown. */
  background: string
}

/** The page around its scroll position, captured ahead of time so a scroll
 *  can show it before the next frame arrives. */
export interface PreviewBackdrop {
  path: string
  viewport: [number, number]
  /** Scroll metrics when it was captured (page height, offset). */
  scroll: PreviewScroll
  /** Viewport-sized slices at their document offsets (CSS px), captured at
   *  the session's full device scale. */
  slices: Array<{ y: number; frame: string; type?: 'png' | 'jpeg' }>
  /** Fixed/stuck elements alone on transparency (PNG), or null if none. */
  overlay: string | null
}

/** Snapshot of the remote page: navigation state plus (optionally) a frame. */
export interface PreviewFrame {
  running?: boolean
  /** Base64 image. Null when it matched the etag we already have. */
  frame?: string | null
  /** Encoding of `frame`: lossless PNG at rest, JPEG mid-gesture (default). */
  frame_type?: 'png' | 'jpeg'
  /** Set on an input reply sent with `frame: false`: no bitmap was taken. */
  frame_skipped?: boolean
  etag?: string
  path?: string
  title?: string
  can_go_back?: boolean
  can_go_forward?: boolean
  viewport?: [number, number]
  device_scale_factor?: number
  error?: string
  /** Recent console errors + uncaught exceptions from the previewed page:
   *  last ~5, deduped by text, a full replacement list on every payload
   *  (empty array means none), cleared on hard navigation. */
  console_errors?: PreviewConsoleError[]
  /** The errors above and any the servers logged, and where each stands:
   *  waiting for the user, being fixed, or dismissed. */
  app_errors?: AppErrorDto[]
  /** Scroll position the frame shows; null when the page couldn't report it. */
  scroll?: PreviewScroll | null
}

/** One navigable page of the previewed app, read from its actual router. */
export interface PreviewPage {
  title: string
  path: string
}

/** One app of the previewed project with its navigable pages. */
export interface PreviewApp {
  name: string
  title: string
  pages: PreviewPage[]
}

/** Thrown when the backend reports the session is gone (HTTP 409). */
export class PreviewNotRunningError extends Error {
  constructor(message = 'The preview session is not running.') {
    super(message)
    this.name = 'PreviewNotRunningError'
  }
}

// Starting can scaffold + npm-install a fresh project, which takes minutes.
const START_TIMEOUT_MS = 600_000

function rethrow(error: any): never {
  if (error?.response?.status === 409) {
    throw new PreviewNotRunningError(error.response?.data?.error)
  }
  const data = error?.response?.data
  const message =
    (typeof data?.error === 'string' && data.error) ||
    (typeof data?.detail === 'string' && data.detail) ||
    (error instanceof Error ? error.message : 'Preview request failed')
  throw new Error(message)
}

export const PreviewService = {
  /** Ensure dev servers + browser are running; idempotent. */
  async start(
    projectId: string,
    viewport?: { width: number; height: number },
    deviceScaleFactor?: number
  ): Promise<PreviewFrame> {
    try {
      const response = await api.post(
        `/v1/builder/${projectId}/preview/`,
        { viewport, device_scale_factor: deviceScaleFactor },
        { timeout: START_TIMEOUT_MS }
      )
      return response.data
    } catch (error) {
      rethrow(error)
    }
  },

  /** The project's apps and pages, derived from its real Vue routers. */
  async pages(projectId: string): Promise<PreviewApp[]> {
    try {
      const response = await api.get(`/v1/builder/${projectId}/pages/`)
      return response.data?.apps || []
    } catch (error) {
      rethrow(error)
    }
  },

  /** Poll the latest frame; pass the previous etag to skip unchanged frames.
   *  `probe` asks whether a session is up: nothing running answers with
   *  `running: false` instead of a 409. */
  async frame(projectId: string, etag?: string, opts: { probe?: boolean; showing?: number[] } = {}): Promise<PreviewFrame> {
    try {
      const params: Record<string, string> = {}
      if (etag) params.etag = etag
      if (opts.probe) params.probe = '1'
      // App errors on screen whose state it wants.
      if (opts.showing?.length) params.app_errors = opts.showing.join(',')
      const response = await api.get(`/v1/builder/${projectId}/preview/frame/`, {
        params: Object.keys(params).length ? params : undefined,
      })
      return response.data
    } catch (error) {
      rethrow(error)
    }
  },

  /** Capture the page around its current scroll (slow: once per page). */
  /** `cachedOnly` returns a stored capture or none, never capturing. */
  async backdrop(projectId: string, opts: { cachedOnly?: boolean } = {}): Promise<PreviewBackdrop> {
    try {
      const response = await api.get(`/v1/builder/${projectId}/preview/backdrop/`, {
        timeout: 30000,
        params: opts.cachedOnly ? { cached: 1 } : undefined,
      })
      return response.data
    } catch (error) {
      rethrow(error)
    }
  },

  /** Forward a batch of input events; the response includes a fresh frame
   *  unless `frame: false` (then only where the page scrolled to). */
  async sendInput(
    projectId: string,
    events: PreviewInputEvent[],
    etag?: string,
    opts: { frame?: boolean } = {}
  ): Promise<PreviewFrame> {
    try {
      const body: Record<string, unknown> = { events, etag }
      if (opts.frame === false) body.frame = false
      const response = await api.post(`/v1/builder/${projectId}/preview/input/`, body)
      return response.data
    } catch (error) {
      rethrow(error)
    }
  },

  async navigate(
    projectId: string,
    action: 'goto' | 'back' | 'forward' | 'reload',
    path?: string
  ): Promise<PreviewFrame> {
    try {
      const response = await api.post(`/v1/builder/${projectId}/preview/navigate/`, {
        action,
        path,
      })
      return response.data
    } catch (error) {
      rethrow(error)
    }
  },

  /** Keep the remote viewport in sync with the preview pane's CSS size. */
  async resize(
    projectId: string,
    width: number,
    height: number,
    deviceScaleFactor?: number
  ): Promise<void> {
    try {
      await api.post(`/v1/builder/${projectId}/preview/resize/`, {
        width,
        height,
        device_scale_factor: deviceScaleFactor,
      })
    } catch (error) {
      rethrow(error)
    }
  },
}
