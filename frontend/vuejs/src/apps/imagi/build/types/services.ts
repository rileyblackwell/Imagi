/**
 * Model configuration interface
 */
export interface ModelConfig {
  maxTokens: number;
  rateLimits: {
    tokensPerMinute: number;
    requestsPerMinute: number;
  };
  contextWindow: number;
  capabilities: string[];
}

/**
 * AI Model definition
 */
export interface AIModel {
  id: string;
  name: string;
  provider: 'openai' | 'anthropic' | 'google' | 'local';
  context_window?: number;
  features?: ('chat' | 'code' | 'analysis')[];
  default?: boolean;
  description?: string;
  inputPricePerMTokens?: number;
  outputPricePerMTokens?: number;
  capabilities?: string[];
  maxTokens?: number;
  type?: 'openai' | 'anthropic';
  backend_model?: string;
  api_version?: 'chat' | 'messages' | 'responses'; // Different API versions: chat = OpenAI chat completions, messages = Anthropic messages, responses = OpenAI responses
  /** Shown in the model menu as coming soon, and can't be picked yet. */
  preview?: boolean;
}

/**
 * Map of model configurations by model ID
 */
export const MODEL_CONFIGS: Record<string, ModelConfig> = {
  'claude-haiku-5-5':{
    maxTokens: 1000000,
    rateLimits: {
      tokensPerMinute: 60000,
      requestsPerMinute: 250
    },
    contextWindow: 1000000,
    capabilities: ['code_generation', 'chat', 'analysis']
  },
  'claude-sonnet-5-6':{
    maxTokens: 1000000,
    rateLimits: {
      tokensPerMinute: 60000,
      requestsPerMinute: 250
    },
    contextWindow: 1000000,
    capabilities: ['code_generation', 'chat', 'analysis']
  },
  'claude-opus-5-6':{
    maxTokens: 1000000,
    rateLimits: {
      tokensPerMinute: 60000,
      requestsPerMinute: 250
    },
    contextWindow: 1000000,
    capabilities: ['code_generation', 'chat', 'analysis']
  },
  'claude-fable-5-2':{
    maxTokens: 1000000,
    rateLimits: {
      tokensPerMinute: 60000,
      requestsPerMinute: 250
    },
    contextWindow: 1000000,
    capabilities: ['code_generation', 'chat', 'analysis']
  },
  ...Object.fromEntries(
    ['gpt-6-luna', 'gpt-6.1-terra', 'gpt-6.2-sol', 'gpt-6.3-astra'].map(id => [id, {
      maxTokens: 1000000,
      rateLimits: {
        tokensPerMinute: 60000,
        requestsPerMinute: 250
      },
      contextWindow: 1000000,
      capabilities: ['code_generation', 'chat', 'analysis']
    }])
  )
};

// The models on offer: four Claude, then four GPT, each family ordered
// faster → smarter, the order the composer's model menu lists them in.
// Mirrors the backend registry, including prices (the provider's list price,
// no markup). Opus 5.6 carries the `default` flag: createInstance prefers it
// over list order.
export const AI_MODELS: AIModel[] = [
  {
    id: 'claude-haiku-5-5',
    name: 'Claude Haiku 5.5',
    provider: 'anthropic',
    type: 'anthropic',
    context_window: 1000000,
    features: ['chat', 'code', 'analysis'],
    default: false,
    description: 'Anthropic | Claude Haiku 5.5 — fast and inexpensive, yet capable at most tasks',
    capabilities: ['code_generation', 'chat', 'analysis'],
    maxTokens: 1000000,
    inputPricePerMTokens: 0.1,
    outputPricePerMTokens: 0.5,
    api_version: 'messages'
  },
  {
    id: 'claude-sonnet-5-6',
    name: 'Claude Sonnet 5.6',
    provider: 'anthropic',
    type: 'anthropic',
    context_window: 1000000,
    features: ['chat', 'code', 'analysis'],
    default: false,
    description: 'Anthropic | Claude Sonnet 5.6 — quick and capable, a strong everyday builder',
    capabilities: ['code_generation', 'chat', 'analysis'],
    maxTokens: 1000000,
    inputPricePerMTokens: 2,
    outputPricePerMTokens: 10,
    api_version: 'messages'
  },
  {
    id: 'claude-opus-5-6',
    name: 'Claude Opus 5.6',
    provider: 'anthropic',
    type: 'anthropic',
    context_window: 1000000,
    features: ['chat', 'code', 'analysis'],
    default: true,
    description: 'Anthropic | Claude Opus 5.6 — thoughtful and dependable, with strong judgment on code and design',
    capabilities: ['code_generation', 'chat', 'analysis'],
    maxTokens: 1000000,
    inputPricePerMTokens: 4,
    outputPricePerMTokens: 20,
    api_version: 'messages'
  },
  {
    id: 'claude-fable-5-2',
    name: 'Claude Fable 5.2',
    provider: 'anthropic',
    type: 'anthropic',
    context_window: 1000000,
    features: ['chat', 'code', 'analysis'],
    default: false,
    description: 'Anthropic | Claude Fable 5.2 — frontier intelligence for the hardest work',
    capabilities: ['code_generation', 'chat', 'analysis'],
    maxTokens: 1000000,
    inputPricePerMTokens: 8,
    outputPricePerMTokens: 40,
    api_version: 'messages'
  },
  {
    id: 'gpt-6-luna',
    name: 'GPT 6 Luna',
    provider: 'openai',
    type: 'openai',
    features: ['chat', 'code', 'analysis'],
    default: false,
    description: 'OpenAI | GPT 6 Luna — fast and inexpensive, capable at most everyday edits',
    capabilities: ['code_generation', 'chat', 'analysis'],
    inputPricePerMTokens: 0.1,
    outputPricePerMTokens: 0.5,
    api_version: 'responses'
  },
  {
    id: 'gpt-6.1-terra',
    name: 'GPT 6.1 Terra',
    provider: 'openai',
    type: 'openai',
    features: ['chat', 'code', 'analysis'],
    default: false,
    description: "OpenAI | GPT 6.1 Terra — quick and capable at half Sol's price",
    capabilities: ['code_generation', 'chat', 'analysis'],
    inputPricePerMTokens: 1,
    outputPricePerMTokens: 5,
    api_version: 'responses'
  },
  {
    id: 'gpt-6.2-sol',
    name: 'GPT 6.2 Sol',
    provider: 'openai',
    type: 'openai',
    features: ['chat', 'code', 'analysis'],
    default: false,
    description: 'OpenAI | GPT 6.2 Sol — near-Astra intelligence at a fraction of the price',
    capabilities: ['code_generation', 'chat', 'analysis'],
    inputPricePerMTokens: 2,
    outputPricePerMTokens: 10,
    api_version: 'responses'
  },
  {
    id: 'gpt-6.3-astra',
    name: 'GPT 6.3 Astra',
    provider: 'openai',
    type: 'openai',
    features: ['chat', 'code', 'analysis'],
    default: false,
    description: "OpenAI | GPT 6.3 Astra — OpenAI's most capable model, for the hardest work",
    capabilities: ['code_generation', 'chat', 'analysis'],
    inputPricePerMTokens: 8,
    outputPricePerMTokens: 40,
    api_version: 'responses'
  }
];

// Gemini's lineup, shown in the model menu so people can see what's coming.
// The server can't run them yet (Gemini can't be connected), so they are
// marked `preview` and the menu won't let anyone pick one. Once the backend
// registry serves Gemini, drop the flag and let the server's list carry them.
export const PREVIEW_MODELS: AIModel[] = [
  {
    id: 'gemini-flash',
    name: 'Gemini Flash',
    provider: 'google',
    features: ['chat', 'code', 'analysis'],
    default: false,
    description: 'Google | Gemini Flash — fast and inexpensive, good for everyday edits',
    preview: true,
  },
  {
    id: 'gemini-pro',
    name: 'Gemini Pro',
    provider: 'google',
    features: ['chat', 'code', 'analysis'],
    default: false,
    description: "Google | Gemini Pro — Google's most capable model, for harder work",
    preview: true,
  },
];

/** Whether a model is only shown as coming soon. */
export function isPreviewModel(id?: string | null): boolean {
  return !!id && PREVIEW_MODELS.some(m => m.id === id)
}

/** Which family serves a model. Unknown ids read as Anthropic, the default
 *  model's provider. */
export function modelProvider(modelId?: string | null): 'anthropic' | 'openai' {
  const id = canonicalModelId(modelId)
  return AI_MODELS.find(m => m.id === id)?.provider === 'openai' ? 'openai' : 'anthropic'
}

/** OpenAI's processing tiers. '' is Standard; Fast and Ultrafast trade a
 *  higher price per token for faster output. Mirrors the backend's
 *  SERVICE_TIER_CHOICES and each model's `service_tiers`. */
export type ServiceTier = '' | 'fast' | 'ultrafast';

export interface ServiceTierOption {
  id: ServiceTier;
  name: string;
  /** How many times the standard price it bills at. */
  multiplier: number;
  description: string;
}

export const SERVICE_TIERS: ServiceTierOption[] = [
  { id: '', name: 'Standard', multiplier: 1, description: 'The normal speed and price' },
  { id: 'fast', name: 'Fast', multiplier: 2, description: 'About twice as fast' },
  { id: 'ultrafast', name: 'Ultrafast', multiplier: 6, description: 'Up to eight times as fast' },
];

/** The faster tiers each model offers. Claude models have none. */
const MODEL_SERVICE_TIERS: Record<string, ServiceTier[]> = {
  'gpt-6-luna': ['fast'],
  'gpt-6.1-terra': ['fast'],
  'gpt-6.2-sol': ['fast', 'ultrafast'],
  'gpt-6.3-astra': ['fast'],
};

export function supportsServiceTier(modelId: string | null | undefined, tier: string | null | undefined): boolean {
  if (!modelId || !tier) return false
  return (MODEL_SERVICE_TIERS[modelId] ?? []).includes(tier as ServiceTier)
}

/** The tier a request on this model carries: the chosen one when the model
 *  offers it, otherwise Standard. */
export function serviceTierForModel(modelId: string | null | undefined, tier: string | null | undefined): ServiceTier {
  return supportsServiceTier(modelId, tier) ? (tier as ServiceTier) : ''
}

/** Models the platform used to offer, mapped to the current model for their
 *  tier. A stored conversation or an older tab can still carry one. Mirrors
 *  the backend's LEGACY_MODEL_ALIASES. */
export const LEGACY_MODEL_ALIASES: Record<string, string> = {
  'gpt-5.6-luna': 'claude-haiku-5-5',
  'gpt-5.6-terra': 'claude-opus-5-6',
  'gpt-5.6-sol': 'claude-opus-5-6',
  // Superseded within their own family (2026-12-17 and 2026-12-28).
  'claude-fable-5-1': 'claude-fable-5-2',
  'gpt-6.1-sol': 'gpt-6.2-sol',
  'gpt-6-astra': 'gpt-6.3-astra',
  'claude-opus-5-5': 'claude-opus-5-6',
  'claude-sonnet-5-5': 'claude-sonnet-5-6',
};

/** The current id for a model: a retired id becomes its successor. */
export function canonicalModelId(modelId: string): string;
export function canonicalModelId(modelId: string | null | undefined): string | null;
export function canonicalModelId(modelId: string | null | undefined): string | null {
  if (!modelId) return null;
  return Object.prototype.hasOwnProperty.call(LEGACY_MODEL_ALIASES, modelId)
    ? LEGACY_MODEL_ALIASES[modelId]!
    : modelId;
}

/**
 * Reasoning effort levels — how much reasoning the model uses per request.
 */
// One effort ladder for every model, ordered faster → smarter: Claude's
// output_config.effort levels. Must stay in step with the backend's
// REASONING_EFFORT_CHOICES.
export type ReasoningEffort = 'low' | 'medium' | 'high' | 'xhigh' | 'max';

export interface ReasoningEffortOption {
  id: ReasoningEffort;
  name: string;
  /** One short line the picker shows under the name. */
  description: string;
}

export const REASONING_EFFORTS: ReasoningEffortOption[] = [
  { id: 'low', name: 'Low', description: 'Quick answers for small edits' },
  { id: 'medium', name: 'Medium', description: 'The balanced default for everyday building' },
  { id: 'high', name: 'High', description: 'Deeper thinking for multi-step work' },
  { id: 'xhigh', name: 'Extra High', description: 'Thorough work on the hardest tasks' },
  { id: 'max', name: 'Max', description: 'Everything the model has, whatever it takes' },
];

export const DEFAULT_REASONING_EFFORT: ReasoningEffort = 'medium';

// Rungs the platform used to offer (or claimed to), mapped onto the ladder.
// A client tab from before the ladder was unified can still send them, and a
// selection persisted back then can still be restored from storage.
export const LEGACY_REASONING_EFFORT_ALIASES: Record<string, ReasoningEffort> = {
  minimal: 'low',
  none: 'low',
};

/** The effort options a model accepts, ordered faster → smarter. Every model
 *  shares the one ladder; OpenAI's stops at Extra High, since Max is
 *  Claude's alone. */
export function reasoningEffortsForModel(modelId?: string | null): ReasoningEffortOption[] {
  return modelProvider(modelId) === 'openai'
    ? REASONING_EFFORTS.filter(option => option.id !== 'max')
    : REASONING_EFFORTS;
}

/** Re-seat an effort onto the ladder: an effort already on it passes through,
 *  a legacy alias ('minimal', 'none') lands on its nearest rung, and anything
 *  else — empty, unknown, or garbage from another session — falls back to the
 *  default. Takes a plain string because the value may come from storage or an
 *  older client rather than from typed code. */
export function clampEffortToModel(
  effort: string | null | undefined,
  modelId?: string | null
): ReasoningEffort {
  if (!effort) return DEFAULT_REASONING_EFFORT;
  const options = reasoningEffortsForModel(modelId);
  const onLadder = options.find(option => option.id === effort);
  if (onLadder) return onLadder.id;
  // Above the model's top rung (Max on an OpenAI model): its top rung.
  if (REASONING_EFFORTS.some(option => option.id === effort)) return options[options.length - 1]!.id;
  return Object.prototype.hasOwnProperty.call(LEGACY_REASONING_EFFORT_ALIASES, effort)
    ? LEGACY_REASONING_EFFORT_ALIASES[effort]!
    : DEFAULT_REASONING_EFFORT;
}

// Conversation / agent instance types

/** What role a conversation plays in the workspace (lead thread / task / plain chat). */
export type ConversationKind = 'chat' | 'lead' | 'task';

/** Review lifecycle for kind='task' conversations ('' for everything else).
 *  'input' = the subagent asked a question and is parked until it's answered. */
export type TaskReviewStatus =
  | ''
  | 'active'
  | 'input'
  | 'ready'
  /** Its run died (error, or a cap hit mid-stream): nothing merged, worktree kept */
  | 'failed'
  | 'accepted'
  | 'dismissed';

/** How a background task surfaces back into the main thread's queue. */
/** What a subagent put in the main thread's queue on its way out.
 *  'done' is finished work already applied to the project — a notice to read,
 *  never an approval to give; 'question' is the one thing a subagent needs
 *  back; 'ready' is one of several takes waiting to be picked between; 'error'
 *  is a run that died. */
export type CheckInKind = 'done' | 'ready' | 'question' | 'error';

/** One entry in the main thread's processing queue. */
export interface CheckInDto {
  id: number;
  kind: CheckInKind;
  /** Question text, completion summary, or error message */
  body: string;
  /** A question's one-tap answers, when it came with them */
  options?: string[];
  /** A question's SVG sketch, when it came with one */
  visual?: string;
  status: 'pending' | 'resolved';
  created_at: string;
  resolved_at: string | null;
  project_id: number | null;
  lead_id: number | null;
  /** Enough of the checking-in task to render and act on the card */
  task: {
    id: number;
    title: string;
    /** The job in the user's own language — the name its card goes by */
    goal: string;
    kind: ConversationKind;
    review_status: TaskReviewStatus;
    variant_group: string;
    has_worktree: boolean;
    is_running: boolean;
  };
}

/** One background task staged by the lead agent's dispatch_task tool. The
 *  client fires its run; the brief is also persisted server-side. */
export interface DispatchedTaskDto {
  conversation_id: number;
  title: string;
  brief: string;
  /** The same job in the user's language, for the main thread's card */
  goal: string;
  /** What the subagent is about to do, in the user's language — the card's
   *  body while it works (three to five sentences from the lead) */
  overview: string;
  variant_group: string;
  parent: number;
  model_name: string;
  /** The thinking and speed it starts on (the person's thread defaults, or
   *  its source's when it is a fork). */
  reasoning_effort?: string;
  service_tier?: string;
  /** The lead asked for work a subagent is already doing: the server returned
   *  that existing task instead of staging a new one, so it is linked on the
   *  reply but its run is NOT started again. */
  already_running?: boolean;
  /** Held on the schedule until the threads it waits on land: the server
   *  starts it then, so the client must not. */
  waiting?: boolean;
  placement?: ThreadPlacement;
  depends_on_threads?: number[];
  forked_from?: number | null;
  /** Not a new subagent: the lead forwarded a follow-up to one it already has.
   *  `brief` is that message, delivered as the subagent's next turn (after its
   *  current run, if it is mid-run) instead of a fresh dispatch. */
  follow_up?: boolean;
}

/** What an ask_user question came with: short answers the user can pick with
 *  one tap, and a small SVG sketch (sanitized before it is drawn). */
export interface AgentQuestion {
  options?: string[];
  visual?: string;
}

/** A transcript's link to a subagent the lead kicked off during that reply —
 *  just enough to render the card and jump to the task's thread. */
export interface DispatchedTaskRef {
  conversationId: number;
  title: string;
}

/** Where a thread stands on the coordinator's schedule. */
export type ThreadTaskStatus =
  | 'waiting' | 'blocked' | 'queued' | 'running' | 'input' | 'done' | 'failed' | 'cancelled'

/** How the coordinator placed a unit of work: on a new thread in parallel,
 *  after a thread's current job on that same thread, or on a fork of a
 *  thread that inherits its conversation. */
export type ThreadPlacement = 'new' | 'append' | 'fork'

/** Another thread, as a schedule line names it. */
export interface ScheduleThreadRef {
  id: number
  /** The job in the user's language */
  title: string
  review_status: TaskReviewStatus
  /** That thread's own task status (on waits_on entries) */
  status?: ThreadTaskStatus
}

/** A thread's place on the schedule: its current task, how and why it was
 *  placed, what it waits for, and what it was forked from. */
export interface ThreadScheduleDto {
  task_id: number | null
  status: ThreadTaskStatus | ''
  placement: ThreadPlacement
  /** The coordinator's one line on why it was placed this way */
  reason: string
  /** Threads whose work must land before this one starts */
  waits_on: ScheduleThreadRef[]
  /** Jobs lined up on this thread behind the current one */
  queued_after: number
  forked_from: ScheduleThreadRef | null
}

export type ProjectMemoryFolderId = 'app' | 'decisions' | 'build' | 'preferences'

/** One memory: a title agents scan first, and details they open when needed. */
export interface ProjectMemoryEntry {
  id: number
  /** folder/slug, how agents name it */
  path: string
  folder: ProjectMemoryFolderId
  title: string
  body: string
  /** Kept: automatic saving and the daily tidy-up leave it as it is */
  kept: boolean
  author: ProjectMemoryAuthor
  updated_at: string
}

export interface ProjectMemoryFolder {
  id: ProjectMemoryFolderId
  /** What the user sees, like "Decisions" */
  label: string
  entries: ProjectMemoryEntry[]
}

/** A memory as it was, inside a change. */
export interface ProjectMemorySnapshot {
  path: string
  folder: ProjectMemoryFolderId
  title: string
  body: string
  kept: boolean
}

/**
 * One thing a memory change did: a memory added, changed or removed, or the
 * summary rewritten. Changes from before memories had titles carry only
 * `section` and `text`.
 */
export interface ProjectMemoryLine {
  op: 'add' | 'update' | 'remove' | 'summary'
  /** The memory's title, or the summary's new text */
  text: string
  path?: string
  folder?: ProjectMemoryFolderId
  title?: string
  body?: string
  kept?: boolean
  /** For update: the memory before; for summary: the summary before */
  before?: ProjectMemorySnapshot | string
  /** Older changes only */
  section?: string
}

/**
 * 'auto': saved on its own from a coordinator turn or a landed thread.
 * 'tidy': the daily tidy-up.
 */
export type ProjectMemoryAuthor = 'user' | 'coordinator' | 'thread' | 'auto' | 'tidy'

/** One write to the project's memory, newest first in the memory view. */
export interface ProjectMemoryChange {
  id: number
  author: ProjectMemoryAuthor
  source: { id: number; kind: string; title: string } | null
  lines: ProjectMemoryLine[]
  created_at: string
  undone: boolean
}

/** A thread's memory, saved when its work lands. */
export interface ProjectMemoryNote {
  folder?: ProjectMemoryFolderId
  title?: string
  details?: string
  kept?: boolean
  /** The title, or an older note's line */
  text: string
}

/**
 * The project's shared memory: a short summary and titled memories in
 * folders. Every agent reads the summary and the titles, and opens a
 * memory's details when it needs them.
 */
export interface ProjectMemory {
  summary: string
  summary_max_chars: number
  folders: ProjectMemoryFolder[]
  /** Bumped on every write */
  version: number
  updated_at: string | null
  /** When the daily tidy-up last ran */
  tidied_at: string | null
  changes: ProjectMemoryChange[]
  /** Threads' memories, saved when each thread's work lands */
  pending: Array<{
    thread: { id: number; title: string }
    notes: ProjectMemoryNote[]
  }>
}

export interface ConversationDto {
  id: number;
  title: string;
  model_name: string;
  /** The effort this conversation runs at (saved from its composer) */
  reasoning_effort?: string;
  /** The OpenAI processing tier it runs at ('' = Standard) */
  service_tier?: string;
  project_id: number | null;
  kind: ConversationKind;
  /** Lead conversation this task was dispatched from */
  parent: number | null;
  review_status: TaskReviewStatus;
  /** Groups best-of-N sibling tasks spawned from one prompt */
  variant_group: string;
  /** True while this task has an unmerged worktree to review */
  has_worktree: boolean;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
  last_message_preview: string;
  /** The last assistant message, whole (generously capped server-side): a
   *  finished task's summary of its changes, or the question it stopped on.
   *  The dispatch card renders this in full — the preview above is for list
   *  rows and may cut the summary short. */
  last_assistant_summary?: string;
  /** What a task was asked to do, in the user's language (the lead's goal, or
   *  a trimmed brief for a task without one). Empty for other kinds. */
  brief?: string;
  /** What a task is about to do, in the user's language — the lead's overview
   *  at dispatch. The dispatch card's body while the run is live. */
  overview?: string;
  /** True while a run is active server-side (staleness-guarded to 10 min) */
  is_running: boolean;
  /** Tokens used across the conversation; null when never captured (unknown, not free) */
  total_tokens: number | null;
  /** A dispatched task's brief, waiting for its run to fire (cleared server-side
   *  when the run starts). Empty for everything else. */
  queued_prompt?: string;
  /** Threads only: where it stands on the coordinator's schedule */
  schedule?: ThreadScheduleDto | null;
}

export interface AgentInstance {
  id: string;                      // local UUID
  conversationId: number | null;   // backend AgentConversation id
  title: string;
  kind: ConversationKind;
  /** conversationId of the lead thread this task was dispatched from */
  parentId: number | null;
  reviewStatus: TaskReviewStatus;
  variantGroup: string;
  hasWorktree: boolean;
  /** Conversation-wide token total; null when never captured (unknown, not free) */
  totalTokens: number | null;
  selectedModelId: string | null;
  selectedEffort: ReasoningEffort;
  /** The OpenAI processing tier picked in the composer ('' = Standard).
   *  Saved on the conversation; only sent to a model that offers it, and
   *  threads the coordinator starts don't inherit it. */
  serviceTier?: ServiceTier;
  selectedFile: any | null;
  conversation: AIMessage[];
  isProcessing: boolean;
  /** What the running agent is doing right now ("Thinking…", "Editing project
   *  files…"). Transient — empty while text is streaming or when idle. */
  statusText: string;
  archivedAt: string | null;
  updatedAt: string;
  lastMessagePreview: string;
  /** The task's closing words, whole: its summary of the changes when it
   *  finished, or the question it stopped to ask. The dispatch card renders
   *  it in full; lastMessagePreview is the clipped list-row version. */
  lastAssistantSummary: string;
  /** What this task was asked to do, in the user's language — the dispatch
   *  card in the main thread shows it for the whole life of the task. */
  brief: string;
  /** What this task is doing, in the user's language — the dispatch card's
   *  body while the run is live; the sign-off takes over once it lands. */
  overview: string;
  messagesLoaded: boolean;
  /** Client-only: a run finished while this instance was not active */
  hasUnread?: boolean;
  /** Client-only: one prompt submitted mid-run, auto-sent when the run ends
   *  (unless the user explicitly stopped it). A second submit replaces it. */
  queuedPrompt?: string | null;
  /** A dispatched brief this task has not started running yet. Cleared when
   *  the client fires the run (the backend clears its own copy then too). */
  pendingBrief?: string | null;
  /** Threads only: its place on the coordinator's schedule */
  schedule?: ThreadScheduleDto | null;
}

/**
 * One file a reply changed: how, by how many lines, and the diff itself
 * (cut short past a cap, with truncated set).
 */
export interface FileChange {
  path: string;
  change: 'added' | 'updated' | 'removed';
  added: number;
  removed: number;
  diff: string;
  truncated?: boolean;
}

/**
 * One entry in the agent's live activity feed (a tool call surfaced to the UI)
 */
export type AgentActivityStep = {
  name: string;
  label: string;
  /** The page of the app the step touched, in its owner's words ("home"), when it was one */
  page?: string;
};

// AI-specific response types
export interface AIMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: string | number;
  code?: string;
  id?: string;
  isStreaming?: boolean;  // Flag for streaming message
  isTyping?: boolean;     // Flag for typing animation
  /** The agent's working-plan snapshot attached to this reply */
  plan?: AgentPlanStep[];
  /** Tool activity recorded while the agent produced this reply */
  activity?: AgentActivityStep[];
  /** Each file the reply changed, with its diff (newer replies only) */
  fileChanges?: FileChange[];
  /** Project files the agent changed during this reply */
  filesChanged?: string[];
  /** Subagents the lead kicked off during this reply — rendered as links
   *  into their threads so the work is one click away from the main thread */
  dispatchedTasks?: DispatchedTaskRef[];
  /** The reply is a question (ask_user) with one-tap answers and/or a sketch */
  question?: AgentQuestion;
  /** Run usage, when the backend reported it (absent means unknown, never free) */
  usage?: { costUsd?: number; inputTokens?: number; outputTokens?: number };
  /** Backend AgentMessage id, once known (hydration or the start event) */
  dbId?: number;
  /**
   * Commit hash of the project state this user message started from.
   * Present only on user messages; powers the inline restore-checkpoint
   * control (conversation and files rewind together).
   */
  checkpoint?: string;
  /** A user-role message the running app sent (its errors), not the user. */
  appError?: boolean;
}

/**
 * One step of the agent's working plan, maintained via its update_plan tool
 */
export interface AgentPlanStep {
  step: string;
  status: 'pending' | 'in_progress' | 'completed';
}

/**
 * Response from the Imagi agent (a single agent that chats + edits files)
 */
export interface AgentResponse {
  response: string;
  conversation_id?: string;
  files_changed?: string[];
  /** Each changed file with its diff */
  file_changes?: FileChange[];
  /** Names of the tools the agent called during the run, in order */
  tool_calls?: string[];
  /** The agent's working plan for multi-step tasks */
  plan?: AgentPlanStep[];
  /** Token usage for the run; omitted when the backend could not track it */
  usage?: { input_tokens?: number; output_tokens?: number; cost_usd?: number };
  /** Background tasks the lead agent staged during this run (dispatch_task) */
  dispatched_tasks?: DispatchedTaskDto[];
  /** The run ended on ask_user: the question's one-tap answers and sketch */
  question?: AgentQuestion;
  single_message?: boolean;
}

// Add the VersionControlResponse interface
export interface VersionControlResponse {
  success: boolean;
  message?: string;
  versions?: Array<{
    hash: string;
    message: string;
    author: string;
    date: string;
    relative_date: string;
  }>;
  commitHash?: string | null;
  error?: string | null;
} 