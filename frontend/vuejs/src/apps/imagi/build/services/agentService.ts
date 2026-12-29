import api, { getAuthToken } from '@/shared/services/api'
import type {
  AIModel,
  AgentActivityStep,
  AgentResponse,
  AgentPlanStep,
  AgentQuestion,
  CheckInDto,
  ConversationKind,
  DispatchedTaskDto,
  DispatchedTaskRef,
  FileChange,
  ProjectMemory,
  ProjectMemoryEntry,
  ProjectMemoryFolderId,
  VersionControlResponse,
  ConversationDto
} from '../types/services'
import { ModelsService } from '@/apps/imagi/build/services/modelsService'

/**
 * Service for talking to the Imagi agent and workspace APIs.
 *
 * A single agent handles all AI interaction (chat + file editing) via
 * streamAgent; the rest of the service covers conversation CRUD and
 * version control.
 */
/** Events the agent stream emits, in the order a run produces them. */
export interface AgentStreamHandlers {
  /** info identifies the persisted user message this run started from and
   *  the pre-run checkpoint commit it can be restored to. */
  onStart?: (conversationId: number, info?: { userMessageId?: number; checkpoint?: string }) => void
  /** A chunk of the agent's reply. Chunks concatenate into the final text. */
  onDelta?: (text: string) => void
  /** args is a small allowlisted extract of the tool's arguments (path,
   *  pattern, query, …) — values are backend-truncated strings. */
  onToolCall?: (name: string, args?: Record<string, string>) => void
  onPlan?: (plan: AgentPlanStep[]) => void
  /** The backend named the thread from its opening exchange. Fires once, as
   *  the first run wraps up, so the sidebar can swap the provisional title. */
  onTitle?: (conversationId: number, title: string) => void
  /** The lead agent delegated work: these task conversations are staged and
   *  their runs should start now, in parallel, while this run keeps going. */
  onTaskDispatch?: (tasks: DispatchedTaskDto[]) => void
}

/**
 * A failed agent run. Carries the HTTP status for pre-stream rejections
 * (409 agent_busy, 401, …) and the backend's error code for in-stream
 * failures ('max_turns' when the run hit its turn cap).
 */
export class AgentStreamError extends Error {
  status?: number
  code?: string
  /** Parsed JSON body of a pre-stream rejection (e.g. the 429
   *  usage_limit_exceeded payload carries window + resets_at). */
  body?: Record<string, unknown>
  /** The run itself reported this ending (an 'error' event): the server has
   *  already recorded it, so the client only has to show it. */
  reported?: boolean

  constructor(
    message: string,
    opts: { status?: number; code?: string; body?: Record<string, unknown>; reported?: boolean } = {}
  ) {
    super(message)
    this.name = 'AgentStreamError'
    this.status = opts.status
    this.code = opts.code
    this.body = opts.body
    this.reported = opts.reported
  }
}

/**
 * The code of the error streamAgent throws when the connection to a run
 * closed before the run said how it ended. The run is not tied to the
 * connection — it keeps going on the server — so this is "stopped
 * watching", not "stopped working": the caller follows the run another way.
 */
export const STREAM_DROPPED = 'stream_dropped'

/**
 * Which page of the app a file belongs to, said the way its owner would say
 * it — or null when the file is not one of their pages.
 *
 * Only the app's own views answer to a name a person would recognise
 * (`HomeView.tsx`, or `HomeView.vue` in an older project, is their home page). Everything else — config, wiring, a
 * shared piece used in three places — has no honest one-word translation, so
 * it gets none, and its step says what happened without naming the file.
 */
export function pageWordsFromPath(path: string): string | null {
  const file = path.split('/').filter(Boolean).pop() || ''
  // Lazy on the stem so the optional "View" is peeled off when it is there:
  // HomeView.tsx and Home.vue are both the home page.
  const vue = /^([A-Za-z][A-Za-z0-9]*?)(View)?\.(?:vue|tsx)$/.exec(file)
  if (!vue) return null
  // Either mark of a page: the name says so, or it lives among the views.
  if (!vue[2] && !path.includes('/views/')) return null
  return vue[1]!.replace(/([a-z0-9])([A-Z])/g, '$1 $2').toLowerCase()
}

/** The page's own words ("home", "contact us") for a tool call's file, or null. */
function pageWords(args?: Record<string, string>): string | null {
  return pageWordsFromPath(args?.path || args?.file_path || '')
}

function pageFrom(args?: Record<string, string>): string | null {
  const words = pageWords(args)
  return words ? `your ${words} page` : null
}

/**
 * What a tool call is called in front of the person paying for the app.
 *
 * These lines are the whole of what a business owner ever sees of HOW their
 * app got built, so they are written for someone who has never opened a code
 * editor: what changed about their app, never which file or function carried
 * the change. A step that cannot be said that way says the plain thing
 * instead ("Updated your app") rather than leaking a path.
 *
 * Shared by the live feed and persisted-metadata hydration, so a replayed
 * transcript reads exactly as it did while streaming.
 */
// Preview browser steps. One 'browser' call carries a turn's actions, named
// in args.actions ("screenshot, left_click"). Looking is reading what the app
// shows; anything else is using it the way a visitor would.
const PREVIEW_LOOK_ACTIONS = new Set([
  'screenshot', 'zoom', 'read_page', 'find', 'get_page_text', 'read_console', 'wait',
])

function labelForBrowser(actions?: string): string {
  const steps = (actions ?? '').split(',').map(step => step.trim()).filter(Boolean)
  if (steps.length > 0 && steps.every(step => step === 'navigate')) return 'Opened a page in the preview'
  if (steps.length === 0 || steps.every(step => step === 'navigate' || PREVIEW_LOOK_ACTIONS.has(step))) {
    return 'Looked at your app in the preview'
  }
  return 'Tried out your app in the preview'
}

export function labelForTool(name: string, args?: Record<string, string>): string {
  const page = pageFrom(args)
  if (name === 'browser') return labelForBrowser(args?.actions)
  switch (name) {
    case 'read_file': return page ? `Looked at ${page}` : 'Looked at your project'
    case 'edit_file':
    case 'update_file': return page ? `Updated ${page}` : 'Updated your app'
    case 'create_file': return page ? `Built ${page}` : 'Added something new to your app'
    case 'delete_file': return 'Removed something from your app'
    case 'grep_files':
    case 'glob_files':
    case 'get_project_tree':
    case 'list_project_files':
    case 'explore_project': return 'Looked through your project'
    case 'update_plan': return 'Planned out the work'
    case 'web_search':
    case 'web_search_call': return 'Looked something up online'
    case 'create_app': return 'Set up a new part of your app'
    case 'check_backend': return "Checked your app's backend"
    case 'check_preview': return 'Tried out your app in the preview'
    case 'server_logs': return 'Checked how your app is running'
    case 'create_directory':
    case 'delete_directory': return 'Tidied up your project'
    case 'dispatch_task': return 'Started a thread'
    case 'message_task': return 'Sent a note to a thread'
    case 'ask_user': return 'Asked you a question'
    default: return 'Worked on your app'
  }
}

/** One activity-feed entry for a tool call (live event or persisted record).
 *
 *  The label is the whole entry. A step used to carry the raw path alongside
 *  it, set in monospace — the one thing on the screen that could not be read
 *  by the person it was shown to. */
export function toolCallToActivityStep(
  name: string,
  args?: Record<string, string>
): AgentActivityStep {
  const page = pageWords(args)
  return page ? { name, label: labelForTool(name, args), page } : { name, label: labelForTool(name, args) }
}

/** AgentMessage.metadata as persisted by the backend (see contract shape). */
interface PersistedMessageMetadata {
  tool_calls?: Array<{ name: string; args?: Record<string, string> }>
  files_changed?: string[]
  file_changes?: FileChange[]
  plan?: AgentPlanStep[]
  usage?: { input_tokens?: number; output_tokens?: number; cost_usd?: number }
  /** Subagents the lead dispatched during this reply (id + title refs) */
  dispatched_tasks?: Array<{ conversation_id?: number; title?: string }>
  /** The reply ended on ask_user: its one-tap answers and sketch */
  question?: AgentQuestion
  /** Pre-run project snapshot, stamped on user messages only */
  checkpoint?: string
  /** The message is the app's errors, sent to the coordinator by the server */
  app_error?: boolean
}

/** One conversation message with its persisted telemetry hydrated. */
export interface ConversationMessageDto {
  id: number
  role: 'user' | 'assistant' | 'system'
  content: string
  timestamp: string
  plan?: AgentPlanStep[]
  activity?: AgentActivityStep[]
  filesChanged?: string[]
  fileChanges?: FileChange[]
  dispatchedTasks?: DispatchedTaskRef[]
  question?: AgentQuestion
  usage?: { costUsd?: number; inputTokens?: number; outputTokens?: number }
  checkpoint?: string
  appError?: boolean
}

/**
 * The error for a request refused before its stream opened. Those answers
 * are plain JSON, not SSE. DRF-style rejections use "detail" (e.g. the 409
 * {"detail": "agent_busy"} when another run holds the project); our own
 * errors use "error".
 */
async function preStreamError(response: Response): Promise<AgentStreamError> {
  let detail = ''
  let errorBody: Record<string, unknown> | undefined
  try {
    const body = await response.json()
    detail = body?.error || body?.detail || ''
    if (body && typeof body === 'object') errorBody = body
  } catch { /* non-JSON body */ }
  return new AgentStreamError(
    detail || `Agent request failed (${response.status})`,
    { status: response.status, body: errorBody }
  )
}

/**
 * Read a run's event stream (a fresh run, or a watch of one already going)
 * through to the run's last event.
 */
async function readRunStream(
  body: ReadableStream<Uint8Array>,
  handlers: AgentStreamHandlers,
  signal?: AbortSignal,
): Promise<AgentResponse> {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let done: AgentResponse | null = null
  let streamError = ''
  let streamErrorCode: string | undefined
  const text: string[] = []
  const toolCalls: string[] = []
  let plan: AgentPlanStep[] = []
  let conversationId: number | undefined
  // The last event's number in the run's log, so a dropped watch can resume
  // right after it instead of replaying the run.
  let lastSeq: number | undefined
  // Tasks already handed to onTaskDispatch, so the 'done' payload's repeat
  // of them cannot start the same background run twice.
  const dispatchedIds = new Set<number>()

  const handleEvent = (event: any) => {
    if (typeof event.seq === 'number') lastSeq = event.seq
    switch (event.type) {
      case 'start':
        conversationId = event.conversation_id
        handlers.onStart?.(event.conversation_id, {
          userMessageId: event.user_message_id,
          checkpoint: event.checkpoint,
        })
        break
      case 'delta':
        text.push(event.text)
        handlers.onDelta?.(event.text)
        break
      case 'tool_call':
        toolCalls.push(event.name)
        handlers.onToolCall?.(event.name, event.args)
        break
      case 'plan':
        plan = event.plan || []
        handlers.onPlan?.(plan)
        break
      case 'title':
        handlers.onTitle?.(event.conversation_id, event.title)
        break
      case 'task_dispatch':
        // Mid-stream so the background runs start while the lead is still
        // talking; ids are tracked to skip the duplicate in 'done'.
        for (const task of (event.tasks || []) as DispatchedTaskDto[]) {
          dispatchedIds.add(task.conversation_id)
        }
        if (event.tasks?.length) handlers.onTaskDispatch?.(event.tasks)
        break
      case 'done':
        done = {
          response: event.response ?? text.join(''),
          conversation_id: event.conversation_id,
          files_changed: event.files_changed || [],
          file_changes: event.file_changes,
          tool_calls: event.tool_calls || toolCalls,
          plan: event.plan || plan,
          // Usage (and its cost) is best-effort on the backend; absent
          // means "unknown", never "free".
          usage: event.usage,
          dispatched_tasks: event.dispatched_tasks,
          question: event.question,
          single_message: event.single_message ?? true,
        }
        // Backstop: the terminal payload repeats every dispatch, so a
        // task whose mid-stream event was missed still gets fired — but
        // one already fired must not run twice.
        {
          const missed = ((event.dispatched_tasks || []) as DispatchedTaskDto[])
            .filter(t => !dispatchedIds.has(t.conversation_id))
          if (missed.length > 0) {
            for (const task of missed) dispatchedIds.add(task.conversation_id)
            handlers.onTaskDispatch?.(missed)
          }
        }
        break
      case 'error':
        streamError = event.error || 'Agent run failed'
        streamErrorCode = event.code
        break
    }
  }

  const droppedAt = () => (conversationId != null || lastSeq != null)
    ? { conversation_id: conversationId, last_seq: lastSeq }
    : undefined

  while (true) {
    let chunk: ReadableStreamReadResult<Uint8Array>
    try {
      chunk = await reader.read()
    } catch (readError) {
      // A user's Stop aborts the read too; that one is theirs to report.
      if (signal?.aborted) throw readError
      // The network went away under the stream (a mobile browser
      // backgrounding the tab, a proxy closing a long request).
      throw new AgentStreamError('The connection to the run dropped.', {
        code: STREAM_DROPPED,
        body: droppedAt(),
      })
    }
    const { value, done: finished } = chunk
    if (finished) break
    buffer += decoder.decode(value, { stream: true })

    // SSE frames are separated by a blank line; the last chunk may be partial.
    const frames = buffer.split('\n\n')
    buffer = frames.pop() ?? ''
    for (const frame of frames) {
      const line = frame.split('\n').find(l => l.startsWith('data: '))
      if (!line) continue
      try {
        handleEvent(JSON.parse(line.slice(6)))
      } catch {
        console.warn('Skipping malformed agent stream frame')
      }
    }
  }

  if (streamError) {
    throw new AgentStreamError(streamError, { code: streamErrorCode, reported: true })
  }
  if (done) return done

  // Stream ended without a terminal event: the connection closed (a proxy
  // ends any request after 15 minutes) or the server went away. Either way
  // the run's outcome is on the server, not in this stream.
  throw new AgentStreamError('The connection to the run dropped.', {
    code: STREAM_DROPPED,
    body: droppedAt(),
  })
}

export const AgentService = {
  /**
   * Run the agent, surfacing output as it arrives.
   *
   * Uses fetch rather than the shared axios client because axios is built on
   * XHR, which cannot expose a response body before it completes.
   */
  async streamAgent(
    projectId: string,
    data: {
      prompt: string;
      model: string;
      reasoningEffort?: string;
      serviceTier?: string;
      file?: any;
      conversationId?: number | string | null;
    },
    handlers: AgentStreamHandlers = {},
    signal?: AbortSignal,
  ): Promise<AgentResponse> {
    if (!data.prompt || !data.model) {
      throw new Error('Prompt and model are required')
    }
    if (!projectId) {
      throw new Error('Project ID is required')
    }

    await ModelsService.checkRateLimit(data.model)

    const config = ModelsService.getConfig({ id: data.model } as AIModel)
    if (ModelsService.estimateTokens(data.prompt) > config.maxTokens) {
      throw new Error(`Prompt is too long for selected model. Please reduce length or choose a different model.`)
    }

    let currentFile = null
    if (data.file) {
      currentFile = {
        path: data.file.path,
        type: data.file.type || this.getFileType(data.file.path),
        content: data.file.content || ''
      }
    }

    const token = getAuthToken()
    const response = await fetch('/api/v1/agents/agent/stream/', {
      method: 'POST',
      signal,
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'text/event-stream',
        ...(token ? { Authorization: `Token ${token}` } : {}),
      },
      body: JSON.stringify({
        message: data.prompt,
        model: data.model,
        reasoning_effort: data.reasoningEffort,
        service_tier: data.serviceTier,
        project_id: String(projectId),
        conversation_id: data.conversationId ?? undefined,
        current_file: currentFile,
      }),
    })

    if (!response.ok || !response.body) throw await preStreamError(response)

    return readRunStream(response.body, handlers, signal)
  },

  /**
   * Watch a thread's run on the server: its events so far, then live ones,
   * through to its end. Watching never starts or stops anything — closing
   * the tab mid-watch leaves the run going.
   *
   * With `after`, picks up right after the last event this tab saw. With
   * work staged and no run yet, waits for the run the server is about to
   * start.
   */
  async watchRun(
    conversationId: number,
    handlers: AgentStreamHandlers = {},
    signal?: AbortSignal,
    after?: number,
  ): Promise<AgentResponse> {
    const token = getAuthToken()
    const query = after != null ? `?after=${after}` : ''
    let response: Response
    try {
      response = await fetch(`/api/v1/agents/conversations/${conversationId}/events/${query}`, {
        signal,
        headers: {
          'Accept': 'text/event-stream',
          ...(token ? { Authorization: `Token ${token}` } : {}),
        },
      })
    } catch (fetchError) {
      if (signal?.aborted) throw fetchError
      throw new AgentStreamError('The connection to the run dropped.', {
        code: STREAM_DROPPED,
        body: { conversation_id: conversationId, last_seq: after },
      })
    }
    if (!response.ok || !response.body) throw await preStreamError(response)
    return readRunStream(response.body, handlers, signal)
  },

  /**
   * Give a thread something to do. The server stages it and starts the
   * thread itself (now, or when the thread's current run ends); the browser
   * only watches. A message already waiting is not staged twice, so a retry
   * is safe.
   */
  async sendToThread(
    conversationId: number,
    message: string,
  ): Promise<ConversationDto & { blocked?: string | null }> {
    const response = await api.post(`/v1/agents/conversations/${conversationId}/send/`, {
      message,
    })
    return response.data
  },

  formatError(error: any): string {
    return ModelsService.formatError(error);
  },

  async createVersion(projectId: string, data: { file_path?: string, description?: string }): Promise<VersionControlResponse> {
    if (!projectId) {
      throw new Error('Project ID is required')
    }

    try {
      // Normalize file path
      let filePath = data.file_path || '/';
      if (filePath !== '/' && !filePath.startsWith('/')) {
        filePath = '/' + filePath;
      }

      // Create payload
      const payload = {
        file_path: filePath,
        description: data.description || 'Project update'
      }

      const response = await api.post(`/v1/builder/${projectId}/versions/`, payload)

      return {
        success: response.data.success !== false,
        message: response.data.message || 'Version created successfully',
        commitHash: response.data.commit_hash || null,
        error: response.data.error || null
      }
    } catch (error: any) {
      return {
        success: false,
        error: this.formatError(error)
      }
    }
  },

  getFileType(filePath: string): string {
    if (!filePath) return 'unknown';

    const extension = filePath.split('.').pop()?.toLowerCase();

    switch (extension) {
      case 'html':
        return 'html';
      case 'css':
        return 'css';
      case 'js':
        return 'javascript';
      case 'json':
        return 'json';
      case 'py':
        return 'python';
      case 'md':
        return 'markdown';
      case 'txt':
        return 'text';
      case 'svg':
        return 'svg';
      case 'jpg':
      case 'jpeg':
      case 'png':
      case 'gif':
        return 'image';
      default:
        return extension || 'unknown';
    }
  },

  // ------------------------------------------------------------
  // Conversation (agent instance) CRUD
  // ------------------------------------------------------------

  async listConversations(projectId: string | number): Promise<ConversationDto[]> {
    const response = await api.get('/v1/agents/conversations/', {
      params: { project_id: String(projectId) }
    })
    return response.data as ConversationDto[]
  },

  async createConversation(projectId: string | number, data: {
    modelName?: string
    title?: string
    /** 'lead' requests are deduped server-side: a project keeps at most one
     *  live lead thread, so racing clients converge on the same one. */
    kind?: ConversationKind
    /** conversationId of the lead thread a task was dispatched from */
    parent?: number | null
    /** Shared uuid grouping best-of-N sibling tasks from one prompt */
    variantGroup?: string
  } = {}): Promise<ConversationDto> {
    const response = await api.post('/v1/agents/conversations/', {
      project_id: Number(projectId),
      model_name: data.modelName,
      title: data.title ?? '',
      ...(data.kind ? { kind: data.kind } : {}),
      ...(data.parent != null ? { parent: data.parent } : {}),
      ...(data.variantGroup ? { variant_group: data.variantGroup } : {}),
    })
    return response.data as ConversationDto
  },

  async getConversation(conversationId: number): Promise<ConversationDto> {
    const response = await api.get(`/v1/agents/conversations/${conversationId}/`)
    return response.data as ConversationDto
  },

  async updateConversation(conversationId: number, patch: {
    title?: string
    model_name?: string
    reasoning_effort?: string
    service_tier?: string
    archived?: boolean
  }): Promise<ConversationDto> {
    const response = await api.patch(
      `/v1/agents/conversations/${conversationId}/`,
      patch
    )
    return response.data as ConversationDto
  },

  /**
   * Release a conversation's server-side running-run marker (clears
   * is_running and lifts the project's agent_busy guard). Cannot halt a run
   * driven by another tab's live stream — there is no server task handle.
   *
   * For a background task this is also how the workspace reports a run that
   * ended without finishing: the task is parked as failed and an error
   * check-in carries `reason` (the client's account of the ending) into the
   * main thread's queue, where the user can retry it.
   */
  async cancelConversationRun(conversationId: number, reason?: string): Promise<ConversationDto> {
    const response = await api.post(
      `/v1/agents/conversations/${conversationId}/cancel/`,
      reason ? { reason } : {}
    )
    return response.data as ConversationDto
  },

  /**
   * Accept a reviewed task: the backend merges its worktree into the
   * canonical tree and marks it accepted. Errors keep the axios shape —
   * a conflicted merge rejects with response.status 409 and response.data
   * { error: 'merge_conflict', detail: <git conflict detail> } (and a live
   * canonical run rejects with the usual { detail: 'agent_busy' } 409).
   */
  async acceptTask(conversationId: number): Promise<{ status: string }> {
    const response = await api.post(`/v1/agents/conversations/${conversationId}/accept/`)
    return response.data as { status: string }
  },

  /** Dismiss a reviewed task: discard its worktree without merging. */
  async dismissTask(conversationId: number): Promise<{ status: string }> {
    const response = await api.post(`/v1/agents/conversations/${conversationId}/dismiss/`)
    return response.data as { status: string }
  },

  /**
   * A conversation's messages, with their persisted run telemetry hydrated.
   *
   * `afterId` asks for only what landed after a message the caller already
   * has — how the main thread picks up reports its subagents filed while the
   * user was sitting in it, without refetching a transcript that may have a
   * run streaming into it right now.
   */
  async getConversationMessages(
    conversationId: number,
    afterId?: number
  ): Promise<ConversationMessageDto[]> {
    const path = `/v1/agents/conversations/${conversationId}/messages/`
    const response = typeof afterId === 'number'
      ? await api.get(path, { params: { after_id: String(afterId) } })
      : await api.get(path)
    // Hydrate persisted run metadata into the same shapes the live stream
    // produces, so a reloaded transcript replays its activity feed verbatim.
    return (response.data as any[]).map((m) => {
      const dto: ConversationMessageDto = {
        id: m.id,
        role: m.role,
        content: m.content,
        timestamp: m.timestamp,
      }
      const meta = m.metadata as PersistedMessageMetadata | null | undefined
      if (!meta) return dto
      if (Array.isArray(meta.tool_calls) && meta.tool_calls.length > 0) {
        dto.activity = meta.tool_calls.map(tc => toolCallToActivityStep(tc.name, tc.args))
      }
      if (Array.isArray(meta.plan) && meta.plan.length > 0) {
        dto.plan = meta.plan
      }
      if (Array.isArray(meta.files_changed) && meta.files_changed.length > 0) {
        dto.filesChanged = meta.files_changed
      }
      if (Array.isArray(meta.file_changes) && meta.file_changes.length > 0) {
        dto.fileChanges = meta.file_changes
      }
      if (Array.isArray(meta.dispatched_tasks) && meta.dispatched_tasks.length > 0) {
        const refs = meta.dispatched_tasks
          .filter(t => typeof t?.conversation_id === 'number')
          .map(t => ({ conversationId: t.conversation_id!, title: t.title || '' }))
        if (refs.length > 0) dto.dispatchedTasks = refs
      }
      if (meta.question && (meta.question.options?.length || meta.question.visual)) {
        dto.question = meta.question
      }
      // Hydrate whatever usage fields were captured — tokens can exist
      // without cost and vice versa. No fields at all means unknown, so the
      // usage object stays absent entirely (never a phantom zero).
      if (meta.usage) {
        const usage: { costUsd?: number; inputTokens?: number; outputTokens?: number } = {}
        if (typeof meta.usage.cost_usd === 'number') usage.costUsd = meta.usage.cost_usd
        if (typeof meta.usage.input_tokens === 'number') usage.inputTokens = meta.usage.input_tokens
        if (typeof meta.usage.output_tokens === 'number') usage.outputTokens = meta.usage.output_tokens
        if (Object.keys(usage).length > 0) dto.usage = usage
      }
      if (typeof meta.checkpoint === 'string' && meta.checkpoint) {
        dto.checkpoint = meta.checkpoint
      }
      if (meta.app_error) dto.appError = true
      return dto
    })
  },

  // ------------------------------------------------------------
  // Check-ins (the main thread's processing queue)
  // ------------------------------------------------------------

  /**
   * The project's pending check-ins, oldest first. Background tasks file
   * these when they finish, need an answer, or fail — the user works
   * through them from the lead thread.
   */
  async listCheckIns(projectId: string | number): Promise<CheckInDto[]> {
    const response = await api.get('/v1/agents/checkins/', {
      params: { project_id: String(projectId) }
    })
    return response.data as CheckInDto[]
  },

  /** The coordinator's schedule for a project (the task graph). */
  async getSchedule(projectId: string | number): Promise<{ tasks: any[] }> {
    const response = await api.get('/v1/agents/schedule/', {
      params: { project_id: String(projectId) }
    })
    return response.data
  },

  /** The project's shared memory, its recent changes and threads' notes. */
  async getMemory(projectId: string | number): Promise<ProjectMemory> {
    const response = await api.get('/v1/agents/memory/', {
      params: { project_id: String(projectId) }
    })
    return response.data as ProjectMemory
  },

  /** Add the user's own memory to a folder. It is kept. */
  async addMemoryEntry(
    projectId: string | number,
    entry: { folder: ProjectMemoryFolderId; title: string; body: string },
  ): Promise<ProjectMemory> {
    const response = await api.post('/v1/agents/memory/entries/', {
      project_id: Number(projectId),
      ...entry,
    })
    return response.data as ProjectMemory
  },

  /**
   * Change one memory. Editing its title or details keeps it; `kept` alone
   * keeps it or lets automatic saving change it again.
   */
  async editMemoryEntry(
    entryId: number,
    fields: Partial<Pick<ProjectMemoryEntry, 'title' | 'body' | 'folder' | 'kept'>>,
  ): Promise<ProjectMemory> {
    const response = await api.patch(`/v1/agents/memory/entries/${entryId}/`, fields)
    return response.data as ProjectMemory
  },

  async deleteMemoryEntry(entryId: number): Promise<ProjectMemory> {
    const response = await api.delete(`/v1/agents/memory/entries/${entryId}/`)
    return response.data as ProjectMemory
  },

  async saveMemorySummary(projectId: string | number, summary: string): Promise<ProjectMemory> {
    const response = await api.put('/v1/agents/memory/summary/', {
      project_id: Number(projectId),
      summary,
    })
    return response.data as ProjectMemory
  },

  /** Undo one change: what it added goes, what it removed or changed comes back. */
  async undoMemoryChange(changeId: number): Promise<ProjectMemory> {
    const response = await api.post(`/v1/agents/memory/changes/${changeId}/undo/`)
    return response.data as ProjectMemory
  },

  /**
   * Clear one queue entry without further action. Accepting, dismissing, or
   * re-running the task resolves its check-ins server-side already; this is
   * for entries the user has simply read (an error, a question they decided
   * not to answer).
   */
  async resolveCheckIn(checkInId: number): Promise<CheckInDto> {
    const response = await api.post(`/v1/agents/checkins/${checkInId}/resolve/`)
    return response.data as CheckInDto
  },

  /**
   * Rewind a conversation (and the project files) to just before the given
   * user message was sent. The backend restores the message's checkpoint
   * commit and deletes the message plus everything after it; the removed
   * prompt text comes back so the composer can offer it for editing.
   */
  /**
   * Turn a dictated clip into prompt text.
   *
   * Multipart rather than the client's JSON default: the clip is binary, and
   * the file name's extension is how OpenAI tells webm from mp4, so it is
   * derived from the blob's type here rather than guessed on the server.
   */
  async transcribeAudio(audio: Blob): Promise<string> {
    const form = new FormData()
    form.append('audio', audio, `dictation.${audioExtension(audio.type)}`)
    const response = await api.post('/v1/agents/agent/transcribe/', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    const text = response.data?.text
    return typeof text === 'string' ? text : ''
  },

  async restoreCheckpoint(
    conversationId: number,
    messageId: number
  ): Promise<{ success: boolean; checkpoint: string; prompt: string }> {
    const response = await api.post(
      `/v1/agents/conversations/${conversationId}/restore/`,
      { message_id: messageId }
    )
    return response.data
  }
};

// Export ModelService for backward compatibility
/** The file extension for a recording's media type — the container only,
 *  since MediaRecorder reports "audio/webm;codecs=opus" and the codec is not
 *  part of the name. Unknown types fall back to webm, the common browser
 *  default; the server checks the real type again. */
export function audioExtension(mimeType: string): string {
  const base = ((mimeType || '').split(';')[0] ?? '').trim().toLowerCase()
  switch (base) {
    case 'audio/mp4':
      return 'mp4'
    case 'audio/x-m4a':
      return 'm4a'
    case 'audio/ogg':
      return 'ogg'
    case 'audio/mpeg':
      return 'mp3'
    case 'audio/wav':
    case 'audio/x-wav':
      return 'wav'
    case 'audio/flac':
      return 'flac'
    default:
      return 'webm'
  }
}

export const ModelService = ModelsService;
