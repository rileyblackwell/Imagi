/**
 * The checkout return stage (PaymentSuccessView, PaymentCancelView) in the
 * Frame look: a headline, its lede, and one product panel (flat, one
 * hairline, a soft drop) in a painted frame, with any detail on a hairline row. Both views render
 * inside PaymentLayout's .frame root, whose --fm-* tokens
 * follow the site theme.
 *
 * The spinner and the entrance rise stay in PaymentLayout's <style>, as
 * keyframe animations (`pay-spinner`, `pay-rise`).
 */
const panel =
  'w-full max-w-[30rem] p-5 max-[560px]:p-4 rounded-[20px] border border-[color:var(--sl-line)] bg-[var(--sl-surface)] [box-shadow:var(--sl-panel-shadow)] text-[14px] leading-[1.5]'

export const pay = {
  stage:
    'relative min-h-screen pt-[calc(3.5rem+clamp(56px,8vw,104px))] pb-[clamp(72px,10vw,120px)]',
  inner: 'max-w-[40rem] mx-auto px-[clamp(16px,4vw,40px)] text-center',
  // The Frame headline size (frame.css); .sl-display sets the weight
  title: 'sl-h1',
  // ! because .frame .sl-lede, on the same element, sets margin.
  lede: '!mt-[18px] !mx-auto !mb-0',
  /** The painted frame round the panel. */
  art: 'fm-art fm-art--dawn fm-art--close lit-box mt-9',
  card: `${panel} text-left text-[color:var(--sl-text)]`,
  cardLoading: `${panel} text-center text-[color:var(--sl-text)]`,
  cardError: `${panel} text-left text-sl-bad`,
  // "Your plan" on the left, its name on the right, as in a panel row
  cardRow:
    'mt-3 pt-3 border-t border-t-[color:var(--sl-line)] flex flex-wrap items-center justify-between gap-x-3 gap-y-1',
  cardLabel: 'm-0 text-[13px] text-[color:var(--sl-muted)]',
  cardValue: 'm-0 text-[14px] font-semibold text-[color:var(--sl-text)]',
  actions: 'flex flex-wrap items-center justify-center gap-3 mt-9',
  spinner:
    'pay-spinner w-8 h-8 mx-auto rounded-[50%] border-[3px] border-[color:var(--sl-line)] border-t-[color:var(--sl-text)]',
}
