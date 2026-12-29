import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

const { fix, dismiss } = vi.hoisted(() => ({ fix: vi.fn(), dismiss: vi.fn() }))
vi.mock('../../services/appErrorService', async (importOriginal) => {
  const real = await importOriginal<typeof import('../../services/appErrorService')>()
  return { ...real, AppErrorService: { fix, dismiss } }
})

import { errorSummary, type AppErrorDto } from '../../services/appErrorService'
import { useAppErrors } from '../useAppErrors'

const waiting = (id: number, extra: Partial<AppErrorDto> = {}): AppErrorDto => ({
  id, text: `TypeError: ${id}`, source: 'page', state: 'waiting', ...extra,
})
const fixing = (id: number, extra: Partial<AppErrorDto> = {}) =>
  waiting(id, { state: 'fixing', to: 'coordinator', conversation_id: 9, ...extra })

describe('useAppErrors', () => {
  let project = '7'
  const onSent = vi.fn()

  beforeEach(() => {
    vi.useFakeTimers()
    project = '7'
    dismiss.mockResolvedValue(undefined)
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.resetAllMocks()
  })
  const errors = () => useAppErrors(() => project, onSent)

  it('sends every waiting error with one press, and only one press', async () => {
    const e = errors()
    e.apply([waiting(1), waiting(2)])
    let answer!: (list: AppErrorDto[]) => void
    fix.mockReturnValue(new Promise((r) => { answer = r }))
    const press = e.fix()
    void e.fix()
    expect(fix).toHaveBeenCalledExactlyOnceWith('7', [1, 2])
    answer([fixing(1, { new: true }), fixing(2, { new: true })])
    await press
    expect(e.waiting.value).toEqual([])
    expect(e.shown.value.map((x) => x.id)).toEqual([1, 2])
    expect(onSent).toHaveBeenCalledWith({ to: 'coordinator', conversation_id: 9 })
  })

  it("isn't undone by a poll that left before the press", async () => {
    const e = errors()
    e.apply([waiting(1)])
    fix.mockResolvedValue([fixing(1)])
    await e.fix()
    e.apply([waiting(1)])
    expect(e.waiting.value).toEqual([])
    // Much later, the same answer means the fix didn't hold.
    vi.advanceTimersByTime(60_000)
    e.apply([waiting(1)])
    expect(e.waiting.value.map((x) => x.id)).toEqual([1])
  })

  it('puts an error that needs an answer before one being fixed', () => {
    const e = errors()
    e.apply([fixing(1), waiting(2)])
    expect(e.shown.value.map((x) => x.id)).toEqual([2])
  })

  it('only hides an error that is being fixed', () => {
    const e = errors()
    e.apply([fixing(1)])
    e.dismiss()
    e.apply([fixing(1)])
    expect(e.shown.value).toEqual([])
    expect(dismiss).not.toHaveBeenCalled()
    e.apply([waiting(1)])
    expect(e.shown.value.map((x) => x.id)).toEqual([1])
  })

  it('drops an answer for the app the user has left', async () => {
    const e = errors()
    e.apply([waiting(1)])
    fix.mockImplementation(async () => {
      project = '8'
      e.clear()
      return [fixing(1)]
    })
    await e.fix()
    expect(e.errors.value).toEqual([])
  })
})

describe('errorSummary', () => {
  it('picks the line that says what went wrong', () => {
    expect(errorSummary(waiting(1, { text: 'TypeError: x\n  at Menu' }))).toBe('TypeError: x')
    expect(errorSummary(waiting(1, {
      source: 'down', text: '[backend server is down] Traceback (most recent call last):\nNameError: x',
    }))).toBe('NameError: x')
  })
})
