import { shallowReactive } from 'vue'
import { ProjectService } from '@/apps/imagi/build/services/projectService'
import { PICTURES_CACHE } from '@/shared/services/appCaches'

/**
 * The app pictures this browser has, by project. Cards read them from here, so
 * a picture that was fetched early (utils/warmProjects.ts) is up in the card's
 * first frame, and a newer one replaces it wherever it is shown.
 *
 * They are also kept in the browser's Cache Storage, so a reload or the next
 * visit starts with them. Signing out deletes them (clearAppDataCaches). Each
 * keeps the version the server gave it, and the server sends the picture again
 * only when it has another version.
 */
interface Picture {
  url: string
  version: string
}

const pictures = shallowReactive(new Map<string, Picture>())
const asking = new Map<string, Promise<boolean>>()
// What was kept from the last visit, being read
let restoring: Promise<void> = Promise.resolve()
// Goes up at sign-out, so an answer to the last session's question is dropped
let session = 0

const stored = async () => (typeof caches === 'undefined' ? null : caches.open(PICTURES_CACHE))
const storedAt = (id: string) => `/app-pictures/${id}`

/** Where this project's picture is, or ''. */
export function pictureUrl(projectId: string | number): string {
  return pictures.get(String(projectId))?.url ?? ''
}

function keep(id: string, image: Blob, version: string) {
  const last = pictures.get(id)
  pictures.set(id, { url: URL.createObjectURL(image), version })
  if (last) URL.revokeObjectURL(last.url)
}

/** Put up the pictures kept from the last visit. */
export function restorePictures(): void {
  restoring = restore()
}

async function restore() {
  const mine = session
  try {
    const store = await stored()
    if (!store) return
    await Promise.all((await store.keys()).map(async (request) => {
      const id = new URL(request.url).pathname.split('/').pop() || ''
      const kept = await store.match(request)
      if (!kept) return
      const image = await kept.blob()
      if (mine === session && !pictures.has(id)) keep(id, image, kept.headers.get('X-Picture-Version') || '')
    }))
  } catch {
    // Storage unavailable: they are fetched instead
  }
}

/** Ask the server for this project's picture if it has changed. Says whether
 * a newer one is being taken. */
export function refreshPicture(projectId: string | number): Promise<boolean> {
  const id = String(projectId)
  const already = asking.get(id)
  if (already) return already
  const mine = session
  const ask = (async () => {
    await restoring // so it knows which version it has
    const { image, version, updating } = await ProjectService.getProjectPicture(id, pictures.get(id)?.version)
    if (mine !== session) return false
    if (image) {
      keep(id, image, version)
      void store(id, image, version)
    }
    return updating
  })().finally(() => {
    if (asking.get(id) === ask) asking.delete(id)
  })
  asking.set(id, ask)
  return ask
}

const ASK_AGAIN_MS = 5000
const MOST_ASKS = 12

let inWorkspace = ''

/** The app open in the workspace, or ''. It is pictured when it is left. */
export function setInWorkspace(projectId: string): void {
  inWorkspace = projectId
}

/** Ask for it, and keep asking while a newer one is being taken, unless the app
 * is being worked on. Resolves at the first answer. */
export async function followPicture(projectId: string | number, asks = 1): Promise<void> {
  if (String(projectId) === inWorkspace) return
  const mine = session
  const updating = await refreshPicture(projectId).catch(() => false)
  if (!updating || asks >= MOST_ASKS) return
  setTimeout(() => {
    if (mine === session) void followPicture(projectId, asks + 1)
  }, ASK_AGAIN_MS)
}

async function store(id: string, image: Blob, version: string) {
  const mine = session
  try {
    const store = await stored()
    if (!store || mine !== session) return
    await store.put(storedAt(id), new Response(image, { headers: { 'X-Picture-Version': version } }))
    if (mine !== session) await store.delete(storedAt(id))
  } catch {
    // Storage full or unavailable: this tab still has it
  }
}

/** Forget the pictures of apps that are gone. */
export async function keepPicturesOf(projectIds: string[]): Promise<void> {
  const ids = new Set(projectIds)
  for (const [id, picture] of pictures) {
    if (ids.has(id)) continue
    pictures.delete(id)
    URL.revokeObjectURL(picture.url)
    try {
      await (await stored())?.delete(storedAt(id))
    } catch {
      // Storage unavailable
    }
  }
}

/** Signed out: this tab forgets them too. */
export function forgetPictures(): void {
  session += 1
  asking.clear()
  for (const { url } of pictures.values()) URL.revokeObjectURL(url)
  pictures.clear()
  // Again, for one that was being kept while sign-out cleared them
  if (typeof caches !== 'undefined') void caches.delete(PICTURES_CACHE).catch(() => {})
}
