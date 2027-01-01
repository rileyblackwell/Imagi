/**
 * When an app was last edited, in the words a person would use: "Edited just
 * now", "Edited 12 minutes ago", "Edited yesterday", then a date. It says what
 * the time is, because a bare "3 hours ago" could be when it was last opened.
 * Returns '' for a missing or unparseable timestamp, so the card can drop
 * the label rather than print "Invalid Date".
 */
export function editedLabel(iso: string | undefined | null, now: Date = new Date()): string {
  if (!iso) return ''
  const then = new Date(iso)
  if (Number.isNaN(then.getTime())) return ''

  const mins = Math.floor((now.getTime() - then.getTime()) / 60000)
  if (mins < 1) return 'Edited just now'
  if (mins < 60) return `Edited ${mins} minute${mins === 1 ? '' : 's'} ago`
  const hours = Math.floor(mins / 60)
  if (hours < 24) return `Edited ${hours} hour${hours === 1 ? '' : 's'} ago`
  const days = Math.floor(hours / 24)
  if (days < 2) return 'Edited yesterday'
  if (days < 7) return `Edited ${days} days ago`

  const date = then.toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    ...(then.getFullYear() === now.getFullYear() ? {} : { year: 'numeric' }),
  })
  return `Edited ${date}`
}
