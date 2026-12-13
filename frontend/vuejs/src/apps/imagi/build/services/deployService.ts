import api from '@/shared/services/api'

/**
 * Client for one-click deploy (backend: Build/services/deploy_service.py).
 *
 * The Deploy button reads where the project's app stands and starts a deploy.
 * Until deploying is switched on for Imagi the server answers that it isn't
 * available yet, and nothing is created.
 */

export type DeploymentState = 'deploying' | 'live' | 'failed'

export interface DeploymentInfo {
  siteName: string
  status: DeploymentState
  url: string | null
  message: string | null
  startedAt: string | null
  liveAt: string | null
}

export interface DeployStatus {
  available: boolean
  /** Why deploying isn't available, in plain words. */
  message: string | null
  /** The name the app's address will use. */
  siteName: string
  deployment: DeploymentInfo | null
}

export class DeployUnavailableError extends Error {}

function toDeployment(raw: any): DeploymentInfo | null {
  if (!raw || typeof raw !== 'object' || typeof raw.site_name !== 'string') return null
  const status: DeploymentState = raw.status === 'live' || raw.status === 'failed' ? raw.status : 'deploying'
  return {
    siteName: raw.site_name,
    status,
    url: typeof raw.url === 'string' && /^https:\/\//.test(raw.url) ? raw.url : null,
    message: typeof raw.message === 'string' ? raw.message : null,
    startedAt: raw.started_at ?? null,
    liveAt: raw.live_at ?? null,
  }
}

function errorText(error: any, fallback: string): string {
  const text = error?.response?.data?.error
  return typeof text === 'string' && text ? text : fallback
}

export const DeployService = {
  async status(projectId: string | number): Promise<DeployStatus> {
    const { data } = await api.get(`/v1/builder/${projectId}/deploy/`)
    return {
      available: !!data?.available,
      message: typeof data?.message === 'string' ? data.message : null,
      siteName: typeof data?.site_name === 'string' ? data.site_name : '',
      deployment: toDeployment(data?.deployment),
    }
  },

  /** Start a deploy. Throws DeployUnavailableError while deploying is off,
   *  and an Error with a plain message for anything else. */
  async start(projectId: string | number, siteName?: string): Promise<DeploymentInfo | null> {
    try {
      const { data } = await api.post(
        `/v1/builder/${projectId}/deploy/`,
        siteName ? { site_name: siteName } : {},
      )
      return toDeployment(data?.deployment)
    } catch (error: any) {
      if (error?.response?.status === 409) {
        throw new DeployUnavailableError(errorText(error, "One-click deploy isn't switched on yet."))
      }
      throw new Error(errorText(error, "Your app couldn't go online just now. Please try again."))
    }
  },
}
