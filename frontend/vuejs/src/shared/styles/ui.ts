/**
 * ui.ts — the signed-in app's shared Tailwind class strings.
 *
 * Every class name here must appear in full, literal form. The Tailwind JIT
 * compiler scans source text, so `text-ink/70` written out survives the
 * production build and `text-ink/${n}` does not.
 */

/**
 * Semantic status tones, shared by every status pill in the product.
 *
 * Keyed by meaning rather than by colour so a caller maps its own vocabulary
 * ('paid', 'delivered', 'done') onto a tone and never onto emerald directly.
 */
export type StatusTone = 'success' | 'danger' | 'info' | 'pending' | 'neutral'

export const statusTones: Record<StatusTone, string> = {
  success: 'border-emerald-200/80 dark:border-emerald-400/25 bg-emerald-50/80 dark:bg-emerald-500/10 text-emerald-700 dark:text-emerald-300',
  danger: 'border-red-200/80 dark:border-red-400/25 bg-red-50/80 dark:bg-red-500/10 text-red-600 dark:text-red-300',
  info: 'border-ink/10 dark:border-blue-400/25 bg-ink/[0.03] dark:bg-blue-400/10 text-blue-700 dark:text-blue-300',
  pending: 'border-amber-200/80 dark:border-amber-400/25 bg-amber-50/80 dark:bg-amber-400/10 text-amber-700 dark:text-amber-300',
  neutral: 'border-ink/10 dark:border-white/15 bg-ink/[0.03] dark:bg-white/[0.04] text-ink/60 dark:text-bone/60',
}
