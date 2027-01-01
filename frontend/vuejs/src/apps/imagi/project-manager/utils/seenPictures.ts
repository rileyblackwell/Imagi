/**
 * The app pictures this tab has shown, as object URLs by project. They stay for
 * as long as the tab does, so the projects page opens with them already up.
 * Project ids are never shared between accounts, and a card asks the server
 * for its picture every time.
 */
const seen = new Map<string, string>()

/** The last picture of this project, or ''. */
export function seenPicture(projectId: string | number): string {
  return seen.get(String(projectId)) ?? ''
}

/** Keep this picture in place of the last one, and say where it is. */
export function keepPicture(projectId: string | number, image: Blob): string {
  const last = seen.get(String(projectId))
  const url = URL.createObjectURL(image)
  seen.set(String(projectId), url)
  if (last) URL.revokeObjectURL(last)
  return url
}
