import api from '@/shared/services/api'

/** An error the running app reported, and where it stands (backend:
 *  app_errors.py). */
export interface AppErrorDto {
  id: number
  text: string
  /** Where it showed: the page, a server's log, or a server that is down. */
  source: 'page' | 'log' | 'down'
  /** Waiting for the user to press Fix it, being fixed, closed by the user,
   *  or its fix has ended. */
  state: 'waiting' | 'fixing' | 'dismissed' | 'done'
  /** While it is being fixed: who has it, and whether this answer is the one
   *  that sent it. */
  to?: 'thread' | 'coordinator'
  conversation_id?: number
  new?: boolean
}

/** The line of an error that says what went wrong: the first one the page
 *  logged, or the last one of a server's log. */
export function errorSummary(error: AppErrorDto): string {
  const lines = error.text.replace(/^\[[^\]]*\]\s*/, '').split('\n').map((l) => l.trim()).filter(Boolean)
  return (error.source === 'page' ? lines[0] : lines[lines.length - 1]) ?? ''
}

export const AppErrorService = {
  /** Start an agent on these errors. */
  async fix(projectId: string, ids: number[]): Promise<AppErrorDto[]> {
    try {
      const response = await api.post(`/v1/builder/${projectId}/preview/errors/`, { action: 'fix', ids })
      return response.data?.app_errors ?? []
    } catch (error: any) {
      const detail = error?.response?.data?.detail
      throw new Error(typeof detail === 'string' && detail ? detail : "That didn't work. Try again.")
    }
  },

  /** Close these errors: they are not asked about again. */
  async dismiss(projectId: string, ids: number[]): Promise<void> {
    await api.post(`/v1/builder/${projectId}/preview/errors/`, { action: 'dismiss', ids })
  },
}
