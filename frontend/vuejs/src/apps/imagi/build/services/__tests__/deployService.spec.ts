import { describe, it, expect, vi, beforeEach } from 'vitest'

const apiMock = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }))
vi.mock('@/shared/services/api', () => ({ default: apiMock }))

import { DeployService, DeployUnavailableError } from '../deployService'

describe('DeployService', () => {
  beforeEach(() => vi.clearAllMocks())

  it('reads where a deploy stands', async () => {
    apiMock.get.mockResolvedValue({ data: {
      available: true, message: null, site_name: 'shop',
      deployment: { site_name: 'shop', status: 'live', url: 'https://shop.up.railway.app', message: null },
    } })
    const result = await DeployService.status(7)
    expect(apiMock.get).toHaveBeenCalledWith('/v1/builder/7/deploy/')
    expect(result.deployment).toMatchObject({ siteName: 'shop', status: 'live', url: 'https://shop.up.railway.app' })
  })

  it('only keeps https addresses', async () => {
    apiMock.get.mockResolvedValue({ data: {
      available: true, site_name: 'shop',
      deployment: { site_name: 'shop', status: 'live', url: 'javascript:alert(1)' },
    } })
    expect((await DeployService.status(7)).deployment?.url).toBeNull()
  })

  it('says when deploying is off', async () => {
    apiMock.post.mockRejectedValue({ response: { status: 409, data: { error: "Not switched on yet." } } })
    await expect(DeployService.start(7)).rejects.toBeInstanceOf(DeployUnavailableError)
  })

  it('passes on a plain error', async () => {
    apiMock.post.mockRejectedValue({ response: { status: 400, data: { error: 'That site name is taken.' } } })
    await expect(DeployService.start(7, 'shop')).rejects.toThrow('That site name is taken.')
    expect(apiMock.post).toHaveBeenCalledWith('/v1/builder/7/deploy/', { site_name: 'shop' })
  })
})
