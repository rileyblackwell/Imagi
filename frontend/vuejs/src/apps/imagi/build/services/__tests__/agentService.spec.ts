import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { AgentService, audioExtension, labelForTool } from '../agentService'

// The service checks rate limits and prompt length before opening the stream.
vi.mock('../modelsService', () => ({
  ModelsService: {
    checkRateLimit: vi.fn().mockResolvedValue(undefined),
    getConfig: () => ({ maxTokens: 128000 }),
    estimateTokens: () => 10,
  },
}))

const { apiGet, apiPost } = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }))

vi.mock('@/shared/services/api', () => ({
  default: { get: apiGet, post: apiPost },
  getAuthToken: () => 'test-token',
}))

/** A fetch Response whose body streams the given chunks verbatim. */
function streamingResponse(chunks: string[]) {
  const encoder = new TextEncoder()
  let i = 0
  return {
    ok: true,
    body: {
      getReader: () => ({
        read: async () =>
          i < chunks.length
            ? { value: encoder.encode(chunks[i++]), done: false }
            : { value: undefined, done: true },
      }),
    },
  }
}

const sse = (event: object) => `data: ${JSON.stringify(event)}\n\n`

describe('AgentService.streamAgent', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn())
  })
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  const call = (handlers = {}) =>
    AgentService.streamAgent('13', { prompt: 'hi', model: 'gpt-6.3-astra' }, handlers)

  it('reports deltas as they arrive and resolves with the done payload', async () => {
    vi.mocked(fetch).mockResolvedValue(
      streamingResponse([
        sse({ type: 'start', conversation_id: 4 }),
        sse({ type: 'delta', text: 'Hel' }),
        sse({ type: 'delta', text: 'lo' }),
        sse({ type: 'tool_call', name: 'read_file', args: { path: 'src/App.vue' } }),
        sse({ type: 'tool_call', name: 'web_search' }),
        sse({
          type: 'done',
          response: 'Hello',
          conversation_id: 4,
          files_changed: ['a.vue'],
          tool_calls: ['read_file', 'web_search'],
          plan: [],
          usage: { input_tokens: 1200, output_tokens: 300, cost_usd: 0.0117 },
          single_message: true,
        }),
      ]) as any,
    )

    const deltas: string[] = []
    const tools: Array<{ name: string; args?: Record<string, string> }> = []
    let started: number | undefined

    const result = await call({
      onStart: (id: number) => { started = id },
      onDelta: (t: string) => deltas.push(t),
      onToolCall: (name: string, args?: Record<string, string>) => tools.push({ name, args }),
    })

    expect(started).toBe(4)
    expect(deltas).toEqual(['Hel', 'lo'])
    expect(tools).toEqual([
      { name: 'read_file', args: { path: 'src/App.vue' } },
      { name: 'web_search', args: undefined },
    ])
    expect(result.response).toBe('Hello')
    expect(result.files_changed).toEqual(['a.vue'])
    expect(result.usage).toEqual({ input_tokens: 1200, output_tokens: 300, cost_usd: 0.0117 })
  })

  it('leaves usage undefined when the done event omits it', async () => {
    vi.mocked(fetch).mockResolvedValue(
      streamingResponse([
        sse({ type: 'done', response: 'ok', conversation_id: 2 }),
      ]) as any,
    )
    const result = await call()
    expect(result.usage).toBeUndefined()
  })

  it('reassembles frames split across chunk boundaries', async () => {
    // TCP does not respect message boundaries: a frame can arrive in pieces.
    vi.mocked(fetch).mockResolvedValue(
      streamingResponse([
        'data: {"type": "delta", "te',
        'xt": "split"}\n\ndata: {"type": "do',
        'ne", "response": "split", "conversation_id": 1}\n\n',
      ]) as any,
    )

    const deltas: string[] = []
    const result = await call({ onDelta: (t: string) => deltas.push(t) })

    expect(deltas).toEqual(['split'])
    expect(result.response).toBe('split')
  })

  it('throws when the run reports an error', async () => {
    vi.mocked(fetch).mockResolvedValue(
      streamingResponse([sse({ type: 'error', error: 'model exploded' })]) as any,
    )
    await expect(call()).rejects.toThrow('model exploded')
  })

  it('surfaces the backend error code so callers can offer recovery', async () => {
    vi.mocked(fetch).mockResolvedValue(
      streamingResponse([
        sse({ type: 'error', error: 'Run hit the turn cap', code: 'max_turns' }),
      ]) as any,
    )
    await expect(call()).rejects.toMatchObject({
      message: 'Run hit the turn cap',
      code: 'max_turns',
    })
  })

  it('reports a stream that closed before the run ended as dropped, not failed', async () => {
    // The run outlives its connection, so a stream that just stops is not a
    // result: the caller follows the run on the server instead.
    vi.mocked(fetch).mockResolvedValue(
      streamingResponse([
        sse({ type: 'start', conversation_id: 4 }),
        ': keepalive\n\n',
        sse({ type: 'delta', text: 'partial' }),
      ]) as any,
    )
    const onDelta = vi.fn()
    await expect(call({ onDelta })).rejects.toMatchObject({
      code: 'stream_dropped',
      body: { conversation_id: 4 },
    })
    expect(onDelta).toHaveBeenCalledWith('partial')
  })

  it('reports a network failure mid-stream as dropped', async () => {
    const encoder = new TextEncoder()
    let calls = 0
    vi.mocked(fetch).mockResolvedValue({
      ok: true,
      body: {
        getReader: () => ({
          read: async () => {
            if (calls++ === 0) {
              return { value: encoder.encode(sse({ type: 'start', conversation_id: 9 })), done: false }
            }
            throw new TypeError('Load failed')
          },
        }),
      },
    } as any)
    await expect(call()).rejects.toMatchObject({ code: 'stream_dropped' })
  })

  it('marks errors the run reported itself', async () => {
    vi.mocked(fetch).mockResolvedValue(
      streamingResponse([sse({ type: 'error', error: 'Out of credit', code: 'out_of_credit' })]) as any,
    )
    await expect(call()).rejects.toMatchObject({ code: 'out_of_credit', reported: true })
  })

  it('surfaces a pre-stream error body with its HTTP status', async () => {
    vi.mocked(fetch).mockResolvedValue({
      ok: false,
      status: 401,
      json: async () => ({ error: 'Authentication required' }),
    } as any)
    await expect(call()).rejects.toMatchObject({
      message: 'Authentication required',
      status: 401,
    })
  })

  it('surfaces the agent_busy 409 rejection with its status', async () => {
    vi.mocked(fetch).mockResolvedValue({
      ok: false,
      status: 409,
      json: async () => ({ detail: 'agent_busy' }),
    } as any)
    await expect(call()).rejects.toMatchObject({ message: 'agent_busy', status: 409 })
  })

  it('carries the parsed body of a 429 usage-limit rejection', async () => {
    // The body's window + resets_at feed the "Usage limit reached" bubble.
    vi.mocked(fetch).mockResolvedValue({
      ok: false,
      status: 429,
      json: async () => ({
        error: 'usage_limit_exceeded',
        detail: 'limit reached',
        window: 'week',
        resets_at: '2026-07-22T18:00:00Z',
      }),
    } as any)
    await expect(call()).rejects.toMatchObject({
      status: 429,
      body: {
        error: 'usage_limit_exceeded',
        window: 'week',
        resets_at: '2026-07-22T18:00:00Z',
      },
    })
  })
})

describe('AgentService.watchRun', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn())
  })
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('follows a thread\'s run from its event log to the end', async () => {
    vi.mocked(fetch).mockResolvedValue(
      streamingResponse([
        sse({ type: 'start', conversation_id: 7, seq: 1 }),
        sse({ type: 'delta', text: 'Built it', seq: 2 }),
        sse({ type: 'done', response: 'Built it', conversation_id: 7, seq: 3 }),
      ]) as any,
    )
    const onDelta = vi.fn()

    const result = await AgentService.watchRun(7, { onDelta })

    expect(fetch).toHaveBeenCalledWith(
      '/api/v1/agents/conversations/7/events/',
      expect.objectContaining({ headers: expect.objectContaining({ Authorization: 'Token test-token' }) }),
    )
    expect(onDelta).toHaveBeenCalledWith('Built it')
    expect(result.response).toBe('Built it')
  })

  it('resumes after the last event it saw, and says where a drop left off', async () => {
    vi.mocked(fetch).mockResolvedValue(
      streamingResponse([sse({ type: 'delta', text: 'more', seq: 5 })]) as any,
    )

    await expect(AgentService.watchRun(7, {}, undefined, 4)).rejects.toMatchObject({
      code: 'stream_dropped',
      body: { last_seq: 5 },
    })
    expect(fetch).toHaveBeenCalledWith('/api/v1/agents/conversations/7/events/?after=4', expect.any(Object))
  })

  it('treats a watch that cannot connect as dropped, not as a failed run', async () => {
    vi.mocked(fetch).mockRejectedValue(new TypeError('Failed to fetch'))

    await expect(AgentService.watchRun(7, {}, undefined, 2)).rejects.toMatchObject({
      code: 'stream_dropped',
      body: { conversation_id: 7, last_seq: 2 },
    })
  })
})

describe('AgentService.sendToThread', () => {
  beforeEach(() => {
    apiPost.mockReset()
  })

  it('hands the message to the server, which starts the thread', async () => {
    apiPost.mockResolvedValue({ data: { id: 7, blocked: null } })

    const result = await AgentService.sendToThread(7, 'Make it blue')

    expect(apiPost).toHaveBeenCalledWith('/v1/agents/conversations/7/send/', { message: 'Make it blue' })
    expect(result).toEqual({ id: 7, blocked: null })
  })
})

describe('labelForTool', () => {
  // These lines are the whole of what a business owner ever sees of HOW their
  // app got built, so every one of them has to be readable by someone who has
  // never opened a code editor.
  it.each([
    // A page of their app can be named, so it is.
    ['read_file', { path: 'frontend/src/apps/home/views/HomeView.vue' }, 'Looked at your home page'],
    ['read_file', { path: 'frontend/react/src/apps/home/views/HomeView.tsx' }, 'Looked at your home page'],
    ['edit_file', { path: 'frontend/react/src/apps/home/views/OpeningHoursView.tsx' }, 'Updated your opening hours page'],
    ['edit_file', { path: 'src/views/ContactView.vue' }, 'Updated your contact page'],
    ['create_file', { path: 'src/views/PricingView.vue' }, 'Built your pricing page'],
    // Multi-word view names read as words, not as their file name.
    ['update_file', { file_path: 'src/views/SignInView.vue' }, 'Updated your sign in page'],
    // Anything that is not one of their pages says the plain thing rather
    // than leaking a path.
    ['update_file', { file_path: 'src/main.ts' }, 'Updated your app'],
    ['read_file', { path: 'backend/settings.py' }, 'Looked at your project'],
    ['create_file', { path: 'src/components/Button.vue' }, 'Added something new to your app'],
    ['delete_file', { path: 'src/old.vue' }, 'Removed something from your app'],
    ['read_file', undefined, 'Looked at your project'],
    ['grep_files', { pattern: 'navbar' }, 'Looked through your project'],
    ['glob_files', undefined, 'Looked through your project'],
    ['get_project_tree', undefined, 'Looked through your project'],
    ['list_project_files', undefined, 'Looked through your project'],
    ['update_plan', undefined, 'Planned out the work'],
    ['web_search', { query: 'vue router' }, 'Looked something up online'],
    ['browser', { actions: 'navigate' }, 'Opened a page in the preview'],
    ['browser', { actions: 'navigate, screenshot' }, 'Looked at your app in the preview'],
    ['browser', undefined, 'Looked at your app in the preview'],
    ['browser', { actions: 'screenshot, left_click, type' }, 'Tried out your app in the preview'],
    ['create_app', { app_name: 'shop' }, 'Set up a new part of your app'],
    ['create_directory', { path: 'src/lib' }, 'Tidied up your project'],
    ['delete_directory', { path: 'src/tmp' }, 'Tidied up your project'],
    ['check_backend', {}, "Checked your app's backend"],
    ['some_future_tool', undefined, 'Worked on your app'],
  ] as const)('%s → %s', (name, args, expected) => {
    expect(labelForTool(name, args as Record<string, string> | undefined)).toBe(expected)
  })

  it('never puts a file path or extension in front of the user', () => {
    // The rule behind every case above: whatever the tool was handed, what
    // comes out is a sentence about their app.
    for (const args of [
      { path: 'frontend/vuejs/src/apps/home/views/HomeView.vue' },
      { file_path: 'backend/django/apps/Imagi/Build/services/tools.py' },
      { path: 'src/components/molecules/chat/DispatchCard.vue' },
    ]) {
      for (const tool of ['read_file', 'edit_file', 'create_file', 'delete_file']) {
        const label = labelForTool(tool, args)
        expect(label).not.toMatch(/\/|\.vue|\.ts|\.py/)
      }
    }
  })
})

describe('AgentService task review (accept / dismiss)', () => {
  beforeEach(() => {
    apiPost.mockReset()
  })

  it('accepts a task through the accept endpoint', async () => {
    apiPost.mockResolvedValue({ data: { status: 'accepted' } })
    const result = await AgentService.acceptTask(12)
    expect(apiPost).toHaveBeenCalledWith('/v1/agents/conversations/12/accept/')
    expect(result).toEqual({ status: 'accepted' })
  })

  it('propagates the 409 merge_conflict body so the UI can show its detail', async () => {
    // Axios error shape: the response body rides on error.response.data.
    const conflict = Object.assign(new Error('Request failed with status code 409'), {
      response: {
        status: 409,
        data: { error: 'merge_conflict', detail: 'CONFLICT (content): src/App.vue' },
      },
    })
    apiPost.mockRejectedValue(conflict)
    await expect(AgentService.acceptTask(12)).rejects.toMatchObject({
      response: {
        status: 409,
        data: { error: 'merge_conflict', detail: 'CONFLICT (content): src/App.vue' },
      },
    })
  })

  it('dismisses a task through the dismiss endpoint', async () => {
    apiPost.mockResolvedValue({ data: { status: 'dismissed' } })
    const result = await AgentService.dismissTask(31)
    expect(apiPost).toHaveBeenCalledWith('/v1/agents/conversations/31/dismiss/')
    expect(result).toEqual({ status: 'dismissed' })
  })
})

describe('AgentService.createConversation', () => {
  beforeEach(() => {
    apiPost.mockReset()
  })

  it('sends kind, parent and variant_group when dispatching a task', async () => {
    apiPost.mockResolvedValue({ data: { id: 5 } })
    await AgentService.createConversation(3, {
      modelName: 'claude-opus-5-5',
      kind: 'task',
      parent: 9,
      variantGroup: 'uuid-1',
    })
    expect(apiPost).toHaveBeenCalledWith('/v1/agents/conversations/', {
      project_id: 3,
      model_name: 'claude-opus-5-5',
      title: '',
      kind: 'task',
      parent: 9,
      variant_group: 'uuid-1',
    })
  })

  it('omits the task fields entirely for plain conversations', async () => {
    apiPost.mockResolvedValue({ data: { id: 6 } })
    await AgentService.createConversation(3, { modelName: 'claude-opus-5-5' })
    expect(apiPost).toHaveBeenCalledWith('/v1/agents/conversations/', {
      project_id: 3,
      model_name: 'claude-opus-5-5',
      title: '',
    })
  })
})

describe('AgentService.getConversationMessages', () => {
  beforeEach(() => {
    apiGet.mockReset()
  })

  it('hydrates persisted metadata into activity, plan, filesChanged and usage', async () => {
    apiGet.mockResolvedValue({
      data: [
        { id: 1, role: 'user', content: 'restyle the navbar', timestamp: 't1', metadata: null },
        {
          id: 2,
          role: 'assistant',
          content: 'Done.',
          timestamp: 't2',
          metadata: {
            tool_calls: [
              { name: 'read_file', args: { path: 'src/views/Home.vue' } },
              { name: 'grep_files', args: { pattern: 'navbar' } },
              { name: 'web_search' },
            ],
            files_changed: ['src/views/Home.vue'],
            plan: [{ step: 'Restyle navbar', status: 'completed' }],
            usage: { input_tokens: 1000, output_tokens: 200, cost_usd: 0.012 },
          },
        },
      ],
    })

    const msgs = await AgentService.getConversationMessages(7)

    expect(apiGet).toHaveBeenCalledWith('/v1/agents/conversations/7/messages/')
    expect(msgs[0]).toEqual({
      id: 1, role: 'user', content: 'restyle the navbar', timestamp: 't1',
    })
    // A replayed transcript reads exactly as it did while streaming, in the
    // same plain language — and carries no raw path alongside.
    expect(msgs[1]!.activity).toEqual([
      { name: 'read_file', label: 'Looked at your home page', page: 'home' },
      { name: 'grep_files', label: 'Looked through your project' },
      { name: 'web_search', label: 'Looked something up online' },
    ])
    expect(msgs[1]!.plan).toEqual([{ step: 'Restyle navbar', status: 'completed' }])
    expect(msgs[1]!.filesChanged).toEqual(['src/views/Home.vue'])
    expect(msgs[1]!.usage).toEqual({ costUsd: 0.012, inputTokens: 1000, outputTokens: 200 })
  })

  it('asks for only what arrived after a message it already has', async () => {
    apiGet.mockResolvedValue({ data: [] })

    await AgentService.getConversationMessages(7, 31)

    expect(apiGet).toHaveBeenCalledWith(
      '/v1/agents/conversations/7/messages/',
      { params: { after_id: '31' } }
    )
  })

  it('hydrates token counts even when the persisted metadata has no cost', async () => {
    apiGet.mockResolvedValue({
      data: [
        {
          id: 3,
          role: 'assistant',
          content: 'ok',
          timestamp: 't3',
          metadata: { usage: { input_tokens: 10, output_tokens: 5 } },
        },
      ],
    })
    const msgs = await AgentService.getConversationMessages(8)
    expect(msgs[0]!.usage).toEqual({ inputTokens: 10, outputTokens: 5 })
  })

  it('leaves usage undefined when the metadata carries no usage fields', async () => {
    // Absent usage means "unknown", never "free" — no phantom zero object.
    apiGet.mockResolvedValue({
      data: [
        { id: 4, role: 'assistant', content: 'ok', timestamp: 't4', metadata: { usage: {} } },
        { id: 5, role: 'assistant', content: 'ok', timestamp: 't5', metadata: null },
      ],
    })
    const msgs = await AgentService.getConversationMessages(9)
    expect(msgs[0]!.usage).toBeUndefined()
    expect(msgs[1]!.usage).toBeUndefined()
  })
})

describe('AgentService.transcribeAudio', () => {
  it('posts the clip as multipart, named for its container, and returns the text', async () => {
    apiPost.mockResolvedValue({ data: { text: 'Add a contact page' } })
    const clip = new Blob(['audio'], { type: 'audio/mp4' })

    await expect(AgentService.transcribeAudio(clip)).resolves.toBe('Add a contact page')

    const [url, body, config] = apiPost.mock.calls[0]
    expect(url).toBe('/v1/agents/agent/transcribe/')
    expect(body).toBeInstanceOf(FormData)
    const file = (body as FormData).get('audio') as File
    expect(file.name).toBe('dictation.mp4')
    expect(config.headers['Content-Type']).toBe('multipart/form-data')
  })

  it('returns an empty string when the reply carries no text', async () => {
    apiPost.mockResolvedValue({ data: {} })
    await expect(AgentService.transcribeAudio(new Blob(['a']))).resolves.toBe('')
  })
})

describe('audioExtension', () => {
  it.each([
    ['audio/webm;codecs=opus', 'webm'],
    ['audio/webm', 'webm'],
    ['audio/mp4', 'mp4'],
    ['audio/ogg;codecs=opus', 'ogg'],
    ['audio/wav', 'wav'],
    ['', 'webm'],
  ])('names %s as .%s', (type, ext) => {
    expect(audioExtension(type)).toBe(ext)
  })
})
