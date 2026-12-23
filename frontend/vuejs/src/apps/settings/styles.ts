/**
 * Class strings for the settings page and the AI accounts screen. Every
 * colour is a Spotlight token (`sl-*`), so these only draw inside a
 * `.spotlight` root. Written out in full so Tailwind's scanner keeps them.
 */
/** A panel: the surface on a hairline. */
export const card = 'lit-box rounded-[20px] border border-sl-line bg-sl-surface shadow-sl-card'

/** The one lit button a screen may have. */
export const litBtn =
  'inline-flex items-center justify-center gap-2 h-10 px-5 rounded-full sl-btn-lit text-[0.9375rem] whitespace-nowrap ' +
  'disabled:opacity-50 disabled:cursor-not-allowed focus-ring'

/** Everything else that is a button: the outline pill. */
export const outlineBtn =
  'inline-flex items-center justify-center gap-2 h-10 px-5 rounded-full border border-sl-line-strong bg-sl-chip-bg ' +
  'text-sl-text text-[0.9375rem] font-semibold whitespace-nowrap [transition:background-color_0.2s_ease,border-color_0.2s_ease] ' +
  'hover:enabled:bg-sl-chip-bg-hover hover:enabled:border-sl-text disabled:opacity-50 disabled:cursor-not-allowed focus-ring'

/** A quiet action: no edge until hovered. */
export const quietBtn =
  'inline-flex items-center justify-center gap-2 h-10 px-4 rounded-full text-sl-muted text-[0.9375rem] font-medium whitespace-nowrap ' +
  '[transition:color_0.2s_ease,background-color_0.2s_ease] hover:enabled:text-sl-text hover:enabled:bg-sl-chip-bg-hover ' +
  'disabled:opacity-50 disabled:cursor-not-allowed focus-ring'

/** A quiet action that removes something. */
export const quietDangerBtn =
  'inline-flex items-center justify-center gap-2 h-10 px-4 rounded-full text-sl-bad text-[0.9375rem] font-medium whitespace-nowrap ' +
  '[transition:background-color_0.2s_ease] hover:enabled:bg-sl-chip-bg-hover disabled:opacity-50 disabled:cursor-not-allowed focus-ring'

/** Field label, visible above the field. */
export const label = 'block mb-2 text-[0.875rem] font-semibold text-sl-text'

/** Text field. Pair with `inputOk` or `inputBad`. */
export const input =
  'w-full h-11 px-4 rounded-[12px] border bg-sl-chip-bg text-sl-text text-[0.9375rem] placeholder:text-sl-faint ' +
  'appearance-none focus:outline-none [transition:border-color_0.2s_ease] disabled:opacity-50 disabled:cursor-not-allowed'
export const inputOk = 'border-sl-line-strong hover:border-sl-muted focus:border-sl-focus'
export const inputBad = 'border-sl-bad focus:border-sl-bad'

/** The line under a field that says what's wrong with it. */
export const fieldError = 'mt-2 mb-0 text-[0.875rem] leading-[1.5] text-sl-bad'

/** A one-line muted note. */
export const note = 'm-0 text-[0.875rem] leading-[1.55] text-sl-muted text-pretty'

/** A section's heading and its one-line introduction. */
export const sectionTitle = 'sl-display m-0 text-[clamp(26px,3vw,32px)] leading-[1.1] tracking-[-0.025em]'
export const sectionLede = 'mt-2 mb-0 text-[1rem] leading-[1.55] text-sl-muted text-pretty max-w-[60ch]'
