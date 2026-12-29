"""
Base Agent Service using OpenAI Agents SDK.

This module provides the agent harness for the Imagi workspace: it owns
conversation persistence, context construction (including automatic history
compaction), the agent run loop, and extraction of structured run metadata
(plan, tool calls, changed files) for the workspace UI.
"""

import json
import os
import re
import logging
import time
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from dotenv import load_dotenv

from agents import Agent, MaxTurnsExceeded, Runner, RunConfig
from asgiref.sync import sync_to_async

try:  # ModelSettings location can vary across SDK versions
    from agents import ModelSettings
except ImportError:  # pragma: no cover - defensive fallback
    ModelSettings = None

try:  # Run lifecycle hooks (used for the initial build's cost/time caps)
    from agents import RunHooks
except ImportError:  # pragma: no cover - defensive fallback
    RunHooks = None

try:  # Reasoning config for the OpenAI Responses API
    from openai.types.shared import Reasoning
except ImportError:  # pragma: no cover - defensive fallback
    Reasoning = None

from django.conf import settings
from apps.Imagi.Build.services.api_keys import read_api_key
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.Connections.plan_limits import is_plan_limit_error, mark_plan_limit_reached
from ..models import AgentConversation, AgentMessage, SystemPrompt
from .models_service import compute_cost_usd, get_model_by_id, pricing_model_id, resolve_service_tier
from .openai_transport import close_provider, close_provider_sync, websocket_provider_for
from .file_changes import summarize as summarize_file_changes

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)

# API keys. Claude models are served through the Agents SDK by AnthropicModel,
# GPT models by the SDK's own Responses model over a WebSocket
# (openai_transport), which reads OPENAI_API_KEY (dictation reads its own).
ANTHROPIC_API_KEY = read_api_key('ANTHROPIC_KEY')
OPENAI_API_KEY = read_api_key('OPENAI_KEY')

if not OPENAI_API_KEY:
    # The SDK exports traces to OpenAI by default; with no OpenAI account
    # there is nowhere to send them, and every run would log a warning.
    try:
        from agents import set_tracing_disabled
        set_tracing_disabled(True)
    except ImportError:  # pragma: no cover - defensive fallback
        pass

# Platform defaults for every user's project (see IMAGI_BUILDER in
# imagi/settings.py); fallbacks keep tests and scripts working without it.
_BUILDER_SETTINGS = getattr(settings, 'IMAGI_BUILDER', {})

# Default model for agents
DEFAULT_MODEL = _BUILDER_SETTINGS.get('DEFAULT_MODEL', 'claude-opus-5-6')

# Upper bound on agent-loop iterations for a single request. Roomy on
# purpose: a run should finish the job it was given. What stops a confused
# run from spinning is RUN_COST_CEILING_USD, which measures what actually
# matters — the money a run spends.
MAX_AGENT_TURNS = _BUILDER_SETTINGS.get('MAX_AGENT_TURNS', 100)

# Dispatched background tasks run unattended and are whole-feature sized, so
# they get their own (larger) loop, and continue themselves when they still
# reach it — see _stream_once's turn-cap handling.
TASK_MAX_TURNS = _BUILDER_SETTINGS.get('TASK_MAX_TURNS', 150)
TASK_AUTO_CONTINUE_ROUNDS = _BUILDER_SETTINGS.get('TASK_AUTO_CONTINUE_ROUNDS', 2)

# The most one streamed run may spend at model list prices, across all of its
# continuation rounds, before it stops and asks the user whether to keep
# going. A safety net for a run that loops, not a budget for normal work.
RUN_COST_CEILING_USD = _BUILDER_SETTINGS.get('RUN_COST_CEILING_USD', 10.0)

# The prompt a task hands itself to resume after a turn cap. Written as the
# user would write it, because that is what it is: the next message in the
# task's own thread, against the same worktree and the same plan.
TASK_CONTINUE_PROMPT = (
    "Continue from where you left off. Your previous run stopped partway "
    "through, not because the work was done — pick up the plan you were "
    "working through and finish it. Re-read anything you need to; the files "
    "you already wrote are still there."
)

# Sent to the lead as a corrective turn when its reply narrated a dispatch the
# run never made (the model skipped the dispatch_task call and claimed success
# anyway — see lead_claims_unmade_dispatch). One retry: either the model makes
# the real call now, or it answers without the false claim.
LEAD_DISPATCH_RETRY_PROMPT = (
    "[Automated check] Your last reply tells the user that background work was "
    "started, but you did not make a successful dispatch_task call this turn — "
    "no thread exists and nothing is being built. If the user's request is a "
    "job, call dispatch_task NOW with the full brief, goal and overview, then "
    "reply with ONE short sentence telling the user you are starting a thread "
    "on it and end your turn. If it is a follow-up for a thread you already "
    "have, call message_task for that thread instead. "
    "If you were not actually claiming to have started new "
    "work (for example, a thread from an earlier turn is already on it), "
    "answer the user plainly instead. Never tell the user work was kicked off "
    "unless dispatch_task succeeded in the same turn."
)

# What the user reads when even the corrective turn produced a kickoff claim
# with nothing behind it. Honest failure beats a promise nothing backs.
LEAD_DISPATCH_FAILED_NOTE = (
    "Sorry — I said I'd started that work, but nothing was actually "
    "dispatched. Please send the request again and I'll kick it off properly."
)

# Refresh the running-run marker at most this often while stream events flow,
# so the API's staleness window measures silence since the last event rather
# than total run duration (legitimate runs can outlive the window).
RUN_HEARTBEAT_INTERVAL = 60

# Character budget for conversation history sent to the model. When exceeded,
# older messages are compacted into a short summary (auto-compaction, like
# Claude Code) so long-running conversations keep working instead of growing
# without bound.
HISTORY_MAX_CHARS = 60_000
# How many forks back a thread's inherited context reaches.
FORK_MAX_DEPTH = 3
# How many times in a row a thread whose work clashed with changes that landed
# meanwhile is sent back to reconcile them itself before the user is asked.
MERGE_RETRY_LIMIT = 1
COMPACTED_SNIPPET_CHARS = 120

# How many pages a capped run's note names before summarizing the rest.
CAPPED_NOTE_MAX_PAGES = 6

# How a subagent's outcome reads when it lands back in the main thread.
# 'done' is work that applied itself and needs nothing from the user; the other
# three mirror the check-in kinds, so every card in the queue has a matching
# entry in the transcript.
TASK_REPORT_KINDS = ('done', 'ready', 'question', 'error')

# Cap on a report's text. It is the subagent's own sign-off, which the prompt
# holds to a short paragraph, so this is a runaway guard rather than a display
# length — and it matches the check-in body cap, since they carry the same text.
TASK_REPORT_MAX_CHARS = 2000

# Model used to auto-name a conversation from its opening exchange. Always the
# smallest tier (Haiku) so naming a thread costs the least usage possible — it
# should never feel like it competes with the build itself. Resolved through
# the registry so it tracks the model's real backend id if that ever changes.
TITLE_SUITE_MODEL = _BUILDER_SETTINGS.get('TITLE_MODEL', 'claude-haiku-5-5')


def _clean_title(raw: str) -> Optional[str]:
    """Normalize a model-produced title: take the first line, strip any
    "Title:" label and wrapping quotes, collapse whitespace, drop trailing
    punctuation, and cap the length. Returns None when nothing usable remains.
    """
    stripped = (raw or "").strip()
    if not stripped:
        return None
    title = stripped.splitlines()[0]
    # Drop a leading "Title:" / "Title -" style label and any wrapping quotes.
    title = re.sub(r'^\s*title\s*[:\-]\s*', '', title, flags=re.IGNORECASE)
    title = title.strip().strip('"\'“”‘’').strip()
    title = re.sub(r'\s+', ' ', title).rstrip('.!,;:')
    return title[:80] or None


def generate_conversation_title(user_input: str, assistant_reply: str) -> Optional[str]:
    """Ask a small model for a concise title describing the conversation.

    Draws on the opening request and the agent's reply so the name reflects
    what the thread is actually about. Returns a cleaned 3-6 word title, or
    None when unavailable (no key, API error) so the caller can fall back to
    the provisional first-line title.
    """
    if not ANTHROPIC_API_KEY:
        return None
    try:
        import anthropic

        from .models_service import get_backend_model_id

        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        prompt = (
            "Write a short, specific title for this coding-assistant conversation.\n"
            "Rules: 3-6 words, Title Case, no quotes, no ending punctuation, and "
            "no leading label like 'Title:'. Name the concrete task.\n\n"
            f"User request:\n{(user_input or '').strip()[:800]}\n\n"
            f"Assistant reply:\n{(assistant_reply or '').strip()[:800]}"
        )
        response = client.messages.create(
            model=get_backend_model_id(TITLE_SUITE_MODEL),
            max_tokens=1000,
            messages=[{"role": "user", "content": prompt}],
            # Naming a thread needs next to no reasoning.
            output_config={"effort": "low"},
        )
        if response.stop_reason == "refusal":
            return None
        text = "".join(
            getattr(block, "text", "") for block in response.content
            if getattr(block, "type", "") == "text"
        )
        return _clean_title(text)
    except Exception as e:
        logger.warning(f"Conversation title generation failed: {e}")
        return None


class RunBudgetExceeded(Exception):
    """Raised by the cost-budget hook to stop a run that hit its USD cap.

    Used for the initial build so a runaway or unexpectedly large build can't
    spend more than a configured budget. Files written before the cap are
    already on disk, so callers treat this as a partial (capped) result rather
    than a failure.
    """

    def __init__(self, cost_usd: float, budget_usd: float):
        self.cost_usd = cost_usd
        self.budget_usd = budget_usd
        super().__init__(
            f"Run cost ${cost_usd:.4f} reached its ${budget_usd:.2f} budget"
        )


class RunDeadlineExceeded(Exception):
    """Raised by the run-bounds hook when a run runs out of wall-clock time.

    The initial build is bounded primarily by time, not turns: the founder is
    waiting on it, so "how long until I can see my app" is the number that
    matters. Like RunBudgetExceeded this is a partial result, not a failure —
    every file written before the deadline is already on disk.
    """

    def __init__(self, elapsed_s: float, limit_s: float):
        self.elapsed_s = elapsed_s
        self.limit_s = limit_s
        super().__init__(
            f"Run took {elapsed_s:.1f}s, reaching its {limit_s:.0f}s time limit"
        )


# What a provider says when the account behind Imagi's API key has no money
# left. Matched loosely on purpose: the wording moves between API versions,
# and a false positive only costs a clearer error message.
_OUT_OF_CREDIT_CODES = ('insufficient_quota', 'billing_hard_limit_reached', 'billing_error')
_OUT_OF_CREDIT_PHRASES = (
    'credit balance is too low',
    'exceeded your current quota',
    'insufficient_quota',
    'billing',
)


def provider_out_of_credit(exc: BaseException) -> Optional[str]:
    """The provider ('Anthropic' / 'OpenAI') whose balance ran out, if that is
    what this error is — otherwise None.

    Walks the exception chain: the Agents SDK can re-raise a model error from
    inside its own.
    """
    seen = set()
    current: Optional[BaseException] = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        module = type(current).__module__ or ''
        provider = (
            'Anthropic' if module.startswith('anthropic')
            else 'OpenAI' if module.startswith('openai')
            else None
        )
        if provider:
            status = getattr(current, 'status_code', None)
            body = getattr(current, 'body', None)
            error = body.get('error') if isinstance(body, dict) else None
            fields = [getattr(current, 'code', None), getattr(current, 'type', None)]
            if isinstance(error, dict):
                fields += [error.get('code'), error.get('type')]
            if any(f in _OUT_OF_CREDIT_CODES for f in fields if isinstance(f, str)):
                return provider
            message = str(current).lower()
            if status in (400, 402, 403, 429) and any(p in message for p in _OUT_OF_CREDIT_PHRASES):
                return provider
        current = current.__cause__ or current.__context__
    return None


# The plan name people know, by model provider, for the limit-reached note.
_PLAN_NAMES = {'openai': 'ChatGPT', 'google': 'Gemini'}


def plan_limit_message(model_provider: str) -> str:
    """What the user reads when their own AI plan is at its usage limit."""
    name = _PLAN_NAMES.get(model_provider, 'AI')
    where = (
        " You can see your plan's usage in ChatGPT under Settings > Usage."
        if model_provider == 'openai' else ''
    )
    return (
        f"This stopped because your {name} plan has reached its usage limit. "
        "Progress so far is saved. Send a message to keep going once your "
        f"plan has usage again, or switch to another model.{where}"
    )


def out_of_credit_message(provider: str) -> str:
    """What the user reads when a provider balance is empty."""
    return (
        f"This stopped because the {provider} account Imagi uses has run out "
        f"of credit, so no more work can be done on {provider} models until "
        "it is topped up. Nothing more was spent. Add credit, then try again."
    )


def response_has_tool_calls(response) -> bool:
    """Whether a model response asked for tool calls that have yet to run.

    The SDK names every tool item's type with a '_call' suffix ('function_call',
    'file_search_call', ...), and reasoning/message items never end that way, so
    the suffix is a stable test across tool kinds.
    """
    for item in getattr(response, 'output', None) or ():
        item_type = getattr(item, 'type', '') or ''
        if item_type.endswith('_call'):
            return True
    return False


def make_run_bounds_hook(
    model_id: str,
    budget_usd: Optional[float] = None,
    deadline_at: Optional[float] = None,
    refresh_memory: bool = False,
):
    """A RunHooks that stops a run at its cost and/or wall-clock bound.

    With refresh_memory it also re-reads the project's shared memory after
    each model turn, so an entry another thread committed mid-run reaches
    this one on its next step (project_memory.refresh_context), as a message
    added to the run (append_only_prompt).

    Both are checked after each model turn — the only point the SDK hands us
    control — so a run overshoots by at most the turn in flight.

    A turn that ends over its bound while holding tool calls is allowed to run
    them before the run stops. Raising immediately would throw that turn's work
    away, and for the initial build the turn in flight is usually THE turn: the
    agent spends most of its half-minute generating one large file, and a page
    generated but never written to disk is a build that produced nothing. Tool
    execution is a file write, so waiting for it costs milliseconds.

    deadline_at is an absolute time.monotonic() value, so a multi-run build can
    share one deadline across its runs instead of giving each a fresh budget.

    Returns None when hooks are unavailable or neither bound is usable, so
    callers transparently fall back to the turn cap alone.
    """
    has_budget = bool(budget_usd) and budget_usd > 0
    has_deadline = deadline_at is not None
    if RunHooks is None or not (has_budget or has_deadline or refresh_memory):
        return None

    # The hook is built immediately before its run, so this is the run's start.
    started_at = time.monotonic()

    class _RunBoundsHook(RunHooks):
        # Set once a bound is passed on a turn whose tool calls still need to
        # run; raised before the next model turn starts instead.
        deferred_stop = None
        # The run's aggregate usage as of the last model turn. A run this hook
        # stops loses the SDK result that normally carries its usage, and the
        # initial build ends that way on most runs — so the caller meters it
        # from here instead.
        last_usage = None
        # (seconds, input tokens, output tokens) per model turn, for the
        # first build's timing line.
        turns = []
        _turn_started = None
        _turn_tokens = (0, 0)

        def _token_counts(self, context):
            usage = getattr(context, 'usage', None)
            return (
                getattr(usage, 'input_tokens', 0) or 0,
                getattr(usage, 'output_tokens', 0) or 0,
            )

        def _remember_usage(self, context):
            usage = getattr(context, 'usage', None)
            if usage is not None:
                self.last_usage = usage

        def _exceeded_bound(self, context):
            """The exception for whichever bound this turn passed, if any."""
            if has_deadline:
                now = time.monotonic()
                if now >= deadline_at:
                    return RunDeadlineExceeded(
                        now - started_at, deadline_at - started_at
                    )
            if has_budget:
                usage = getattr(context, 'usage', None)
                input_tokens = getattr(usage, 'input_tokens', 0) or 0
                output_tokens = getattr(usage, 'output_tokens', 0) or 0
                cost = compute_cost_usd(
                    model_id, input_tokens, output_tokens, cached_input_tokens(usage),
                    **long_context_tokens(usage, model_id),
                )
                helpers = getattr(getattr(context, 'context', None), 'helper_cost_usd', 0)
                if cost is not None and isinstance(helpers, (int, float)):
                    cost += helpers
                if cost is not None and cost >= budget_usd:
                    return RunBudgetExceeded(cost, budget_usd)
            return None

        async def on_llm_start(self, context, agent, system_prompt, input_items):  # noqa: ANN001
            self._remember_usage(context)
            self._turn_started = time.monotonic()
            self._turn_tokens = self._token_counts(context)
            # The previous turn's tools have run by now, so this is the first
            # moment a deferred stop costs nothing.
            if self.deferred_stop is not None:
                raise self.deferred_stop

        async def on_llm_end(self, context, agent, response):  # noqa: ANN001
            # The SDK adds the turn's usage before calling this, so the
            # reading is complete through the turn that passes a bound.
            self._remember_usage(context)
            if self._turn_started is not None:
                tokens_in, tokens_out = self._token_counts(context)
                self.turns.append((
                    time.monotonic() - self._turn_started,
                    tokens_in - self._turn_tokens[0],
                    tokens_out - self._turn_tokens[1],
                ))
                self._turn_started = None
            if refresh_memory:
                from .project_memory import refresh_context
                run_context = getattr(context, 'context', None)
                if run_context is not None:
                    await sync_to_async(refresh_context)(run_context)
            # Reached only on an SDK without on_llm_start: the deferred turn's
            # tools have long since run, so stop here rather than never.
            if self.deferred_stop is not None:
                raise self.deferred_stop
            exceeded = self._exceeded_bound(context)
            if exceeded is None:
                return
            if response_has_tool_calls(response):
                self.deferred_stop = exceeded
                return
            raise exceeded

    return _RunBoundsHook()


def build_model_settings(
    reasoning_effort: Optional[str] = None,
    parallel_tool_calls: Optional[bool] = None,
    service_tier: Optional[str] = None,
    tool_choice: Optional[str] = None,
    stateless: bool = False,
):
    """
    Build ModelSettings for an agent, applying a reasoning effort level when one
    is provided (and supported by the installed SDK).

    parallel_tool_calls=False makes the model emit one tool call per turn, so a
    tool with side effects the model cannot see until it returns (dispatch_task
    creating a subagent) cannot be fired twice in the same message.

    service_tier names an OpenAI processing tier ('fast', 'flex', ...) for
    the agent's requests. The SDK has no field for it, so it rides in
    extra_args, which the Responses model merges into every create() call.

    stateless=True is for GPT runs: OpenAI keeps no copy of the responses
    (store=False) and sends each turn's reasoning back encrypted, so the next
    turn can replay it as input. With the default store=true, OpenAI now
    rejects that replay ("does not support reasoning input ... with
    'store=true'"), which stopped every GPT thread on its second turn.

    Returns None when ModelSettings is unavailable, so callers can omit the
    argument entirely and fall back to SDK defaults.
    """
    if ModelSettings is None:
        return None
    kwargs = {}
    if parallel_tool_calls is not None:
        kwargs['parallel_tool_calls'] = parallel_tool_calls
    if tool_choice:
        kwargs['tool_choice'] = tool_choice
    extra_args = {}
    if service_tier:
        extra_args['service_tier'] = service_tier
    if extra_args:
        kwargs['extra_args'] = extra_args
    if stateless:
        kwargs['store'] = False
        kwargs['response_include'] = ['reasoning.encrypted_content']
    if reasoning_effort and Reasoning is not None:
        try:
            # Reasoning's effort literal is OpenAI's ladder, which has no
            # 'max'; Claude's does. The value is only ever read back as a
            # string (AnthropicModel puts it in output_config.effort), so it
            # is set without the OpenAI-side validation.
            return ModelSettings(reasoning=Reasoning.model_construct(effort=reasoning_effort), **kwargs)
        except Exception as e:  # pragma: no cover - defensive
            logger.warning(f"Could not apply reasoning effort '{reasoning_effort}': {e}")
    try:
        return ModelSettings(**kwargs)
    except Exception as e:  # pragma: no cover - defensive
        logger.warning(f"Could not apply model settings {kwargs}: {e}")
        return ModelSettings()


def compact_history(messages: List[Dict[str, str]], max_chars: int = HISTORY_MAX_CHARS) -> List[Dict[str, str]]:
    """Compact a conversation history to fit within a character budget.

    Keeps the most recent messages verbatim and replaces older ones with a
    single summary message listing what was discussed, so the model retains
    a thread of the conversation without the full text.
    """
    total = sum(len(m.get("content") or "") for m in messages)
    if total <= max_chars:
        return messages

    # Walk backwards keeping recent messages until the budget is half-spent;
    # the rest of the budget stays available for the summary + new input.
    kept: List[Dict[str, str]] = []
    budget = max_chars // 2
    used = 0
    for msg in reversed(messages):
        size = len(msg.get("content") or "")
        if kept and used + size > budget:
            break
        kept.append(msg)
        used += size
    kept.reverse()

    dropped = messages[:len(messages) - len(kept)]
    if not dropped:
        return kept

    lines = []
    for msg in dropped:
        first_line = (msg.get("content") or "").strip().splitlines()
        snippet = first_line[0][:COMPACTED_SNIPPET_CHARS] if first_line else ""
        lines.append(f"- {msg.get('role', 'user')}: {snippet}")

    summary = (
        f"[Conversation compacted: {len(dropped)} earlier messages were summarized "
        "to fit the context window. One-line summaries of the omitted messages:]\n"
        + "\n".join(lines)
    )
    return [{"role": "user", "content": summary}] + kept


# Argument keys surfaced with tool_call SSE events so the workspace activity
# feed can show what a tool touched. Allowlisted (rather than passing every
# key through) so bulky values like file contents never ride the stream.
# 'actions' names a browser call's steps (screenshot, left_click, ...).
_TOOL_ARG_KEYS = ('path', 'file_path', 'pattern', 'query', 'app_name', 'url', 'actions')
_TOOL_ARG_MAX_CHARS = 200


def extract_tool_args(raw_item) -> Dict[str, str]:
    """Pull a small display-safe subset of a tool call's arguments.

    Defensive by design: raw arguments come straight from the model and may
    be missing, non-JSON, or oddly shaped — a failure here must never break
    the event stream, so any problem just yields {}.
    """
    try:
        raw_args = getattr(raw_item, 'arguments', None)
        if isinstance(raw_args, str):
            parsed = json.loads(raw_args)
        elif isinstance(raw_args, dict):
            parsed = raw_args
        else:
            return {}
        if not isinstance(parsed, dict):
            return {}
        args: Dict[str, str] = {}
        for key in _TOOL_ARG_KEYS:
            value = parsed.get(key)
            if isinstance(value, (str, int, float, bool)):
                args[key] = str(value)[:_TOOL_ARG_MAX_CHARS]
        return args
    except Exception:
        return {}


def extract_run_metadata(result) -> Dict[str, Any]:
    """Extract structured metadata from an Agents SDK run result.

    Returns the names of tools the agent called and the project files it
    changed, so the API can surface the agent's activity to the workspace UI
    (the way Claude Code shows its tool transcript).
    """
    tool_calls: List[str] = []
    files_changed: List[str] = []

    for item in getattr(result, 'new_items', []) or []:
        item_type = getattr(item, 'type', '')

        if item_type == 'tool_call_item':
            raw = getattr(item, 'raw_item', None)
            name = getattr(raw, 'name', None)
            if name:
                tool_calls.append(name)

        # 'function_call_output' kept as a fallback for older SDK versions
        elif item_type in ('tool_call_output_item', 'function_call_output'):
            output = getattr(item, 'output', None)
            try:
                parsed = json.loads(output) if isinstance(output, str) else output
                if isinstance(parsed, dict) and parsed.get("success") and parsed.get("path"):
                    if parsed["path"] not in files_changed:
                        files_changed.append(parsed["path"])
            except (json.JSONDecodeError, TypeError, AttributeError):
                pass

    return {"tool_calls": tool_calls, "files_changed": files_changed}


def extract_tool_call_records(result) -> List[Dict[str, Any]]:
    """Collect [{name, args?}] for every tool call in a run result.

    Richer than extract_run_metadata's name list: keeps the display-safe
    argument subset (extract_tool_args) so persisted metadata can replay the
    workspace activity feed after a reload.
    """
    records: List[Dict[str, Any]] = []
    for item in getattr(result, 'new_items', []) or []:
        if getattr(item, 'type', '') != 'tool_call_item':
            continue
        raw = getattr(item, 'raw_item', None)
        name = getattr(raw, 'name', None)
        if name:
            record: Dict[str, Any] = {"name": name}
            args = extract_tool_args(raw)
            if args:
                record["args"] = args
            records.append(record)
        elif 'web_search' in str(getattr(raw, 'type', '')):
            # Hosted web-search calls carry no .name; use the same synthetic
            # name the tool_call SSE events use.
            records.append({"name": "web_search"})
    return records


def extract_dispatched_tasks(output) -> Optional[List[Dict[str, Any]]]:
    """The dispatch_task tool's staged tasks from a tool output, or None.

    Defensive like extract_tool_args: tool outputs are model-adjacent strings,
    so any parse problem yields None rather than breaking the event stream.
    """
    try:
        parsed = json.loads(output) if isinstance(output, str) else output
        if (
            isinstance(parsed, dict)
            and parsed.get('success')
            and isinstance(parsed.get('dispatched_tasks'), list)
            and parsed['dispatched_tasks']
        ):
            return parsed['dispatched_tasks']
    except (json.JSONDecodeError, TypeError):
        pass
    return None


def cached_input_tokens(usage) -> int:
    """How many of a usage reading's input tokens came from the prompt cache."""
    details = getattr(usage, 'input_tokens_details', None)
    cached = getattr(details, 'cached_tokens', 0)
    return cached if isinstance(cached, int) else 0


def long_context_tokens(usage, model_id: str) -> Dict[str, int]:
    """The share of a usage reading billed at a model's long-context rates,
    as compute_cost_usd keyword arguments (empty when there is none).

    The rate applies per request, by that request's prompt size, so it is
    read off the reading's per-request entries.
    """
    from .models_service import long_context_threshold

    threshold = long_context_threshold(model_id)
    if not threshold:
        return {}
    counts = {'long_context_input_tokens': 0, 'long_context_cached_tokens': 0,
              'long_context_output_tokens': 0}
    for entry in getattr(usage, 'request_usage_entries', None) or ():
        prompt = getattr(entry, 'input_tokens', 0) or 0
        if prompt <= threshold:
            continue
        counts['long_context_input_tokens'] += prompt
        counts['long_context_cached_tokens'] += cached_input_tokens(entry)
        counts['long_context_output_tokens'] += getattr(entry, 'output_tokens', 0) or 0
    return {key: value for key, value in counts.items() if value}


def usage_payload(usage, model_id: str) -> Optional[Dict[str, Any]]:
    """Token usage (with cost when priceable) from an SDK Usage object, or None.

    An all-zero reading means nothing was tracked (a real run always spends
    input tokens), so it is treated as unavailable rather than reported as
    free.
    """
    input_tokens = getattr(usage, 'input_tokens', None)
    output_tokens = getattr(usage, 'output_tokens', None)
    if not isinstance(input_tokens, int) or not isinstance(output_tokens, int):
        return None
    if not input_tokens and not output_tokens:
        return None
    payload: Dict[str, Any] = {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
    }
    cost = compute_cost_usd(
        model_id, input_tokens, output_tokens, cached_input_tokens(usage),
        **long_context_tokens(usage, model_id),
    )
    if cost is not None:
        payload["cost_usd"] = cost
    return payload


def extract_usage(result, model_id: str) -> Optional[Dict[str, Any]]:
    """Token usage from an SDK run result — see usage_payload.

    The SDK aggregates usage on the run's context wrapper.
    """
    return usage_payload(
        getattr(getattr(result, 'context_wrapper', None), 'usage', None), model_id
    )


def _page_name(path: str) -> str:
    """The user-facing name of the page a file belongs to, if it is one.

    'frontend/react/src/apps/home/views/ContactUsView.tsx' → 'Contact Us'
    (and the same for a .vue page in an older project). Anything that is not a
    page view — a route table, a model, config — has no name the user would
    recognize, so it returns ''.
    """
    normalized = path.replace('\\', '/')
    if '/views/' not in normalized or not normalized.endswith(('.vue', '.tsx')):
        return ''
    stem = normalized.rsplit('/', 1)[-1].rsplit('.', 1)[0]
    for suffix in ('View', 'Page'):
        if stem.endswith(suffix) and len(stem) > len(suffix):
            stem = stem[: -len(suffix)]
    words = re.findall(r'[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z0-9]+|[A-Z]+', stem)
    return ' '.join(words) if words else stem


def _join_names(names: List[str]) -> str:
    """'Home', 'About', 'Contact' → 'Home, About and Contact'."""
    if len(names) == 1:
        return names[0]
    return f"{', '.join(names[:-1])} and {names[-1]}"


def _capped_run_note(files_changed: List[str]) -> str:
    """The message a capped run leaves in its thread.

    A build stopped at its cap is the normal way a time-bounded first build
    ends, so the note reports what landed rather than only that a limit was
    hit — that text is what the user reads in the subagent's thread, and it
    reaches the main thread as well when the task queues for review. The reader
    is the founder, not an engineer, so it names the pages they will recognize
    and never the files underneath them.
    """
    if not files_changed:
        return (
            "I ran out of build time before I could change anything. Tell me "
            "what you'd like me to focus on and I'll get straight to it."
        )
    pages: List[str] = []
    groundwork = False
    for path in files_changed:
        name = _page_name(path)
        if not name:
            groundwork = True
        elif name not in pages:
            pages.append(name)

    opening = "I reached this build's time limit and stopped cleanly."
    if not pages:
        return (
            f"{opening} I got the groundwork of your app in place, but didn't "
            "get as far as finishing a page. Tell me what you'd like me to "
            "start with next."
        )
    shown = pages[:CAPPED_NOTE_MAX_PAGES]
    remaining = len(pages) - len(shown)
    listed = _join_names(shown)
    if remaining > 0:
        listed += f", and {remaining} more"
    plural = len(shown) > 1 or remaining > 0
    built = f"So far your {listed} page{'s are' if plural else ' is'} built"
    if groundwork:
        built += ", along with the setup that holds them together"
    return f"{opening} {built}. Tell me what you'd like to refine or add next."


def dispatch_task_refs(dispatched: Optional[List[Dict[str, Any]]]) -> Optional[List[Dict[str, Any]]]:
    """Display-safe refs to a run's dispatched tasks, for persisted metadata.

    Keeps just enough to render the transcript's subagent link after a reload
    (the conversation id and title) — the brief already lives on the task
    conversation itself.
    """
    if not dispatched:
        return None
    refs = [
        {"conversation_id": t.get("conversation_id"), "title": t.get("title") or ""}
        for t in dispatched
        if t.get("conversation_id")
    ]
    return refs or None


# A lead reply narrating a kickoff: delegation verbs ("kicked off",
# "dispatched", "spun up", "starting a thread on it", "passed it to the
# thread"). Verbs, not the bare nouns: the lead answers status questions
# from its roster ("the thread on your menu is still working"), and a reply
# that merely mentions a thread claims nothing. "Subagent" was the old name
# for a thread and is still matched. A match only ever costs one
# corrective turn, whose prompt lets the model answer plainly if no dispatch
# was intended.
_LEAD_DISPATCH_CLAIM_RE = re.compile(
    r'\bkick(?:ed|ing)?\s+(?:\w+\s+){0,2}?off\b'
    r'|\bdispatch(?:ed|ing)\b'
    r'|\bsp(?:un|inning)\s+up\b'
    r'|\bhand(?:ed|ing)\s+(?:\w+\s+){0,2}?(?:off|over|to)\b'
    r'|\bput(?:ting)?\s+(?:a\s+|another\s+)?(?:sub-?agent|thread|background\s+\w+)\b'
    r'|\b(?:pass(?:ed|ing)?|sent|sending)\s+(?:\w+\s+){0,3}?(?:on\s+)?to\s+(?:the\s+|your\s+|a\s+)?(?:sub-?agent|thread)\b'
    r'|\bstart(?:ed|ing)\s+(?:a\s+|another\s+|a\s+new\s+)?(?:sub-?agent|thread|background\s+(?:task|agent|job|worker))\b',
    re.IGNORECASE,
)


def lead_claims_unmade_dispatch(conversation, context, response_text) -> bool:
    """True when a lead reply claims a kickoff its run never performed.

    The lead's only way to start work is the dispatch_task tool, but a model
    can skip the call and narrate success anyway ("Done — I've kicked off a
    subagent to…"), leaving the user's request silently going nowhere. Every
    real dispatch this run made — including a duplicate resolved to an
    already-running task — lands in context.dispatched_tasks, so a kickoff
    claim with that list empty is a claim nothing backs.
    """
    if getattr(conversation, 'kind', None) != 'lead':
        return False
    if context is None or getattr(context, 'dispatched_tasks', None):
        return False
    return bool(response_text and _LEAD_DISPATCH_CLAIM_RE.search(response_text))


def build_message_metadata(
    tool_calls: Optional[List[Dict[str, Any]]] = None,
    files_changed: Optional[List[str]] = None,
    plan: Optional[List[Dict[str, str]]] = None,
    usage: Optional[Dict[str, Any]] = None,
    dispatched_tasks: Optional[List[Dict[str, Any]]] = None,
    question: Optional[Dict[str, Any]] = None,
    file_changes: Optional[List[Dict[str, Any]]] = None,
) -> Optional[Dict[str, Any]]:
    """Assemble AgentMessage.metadata from a run's artifacts.

    Empty parts are dropped, and None is returned when nothing is worth
    keeping, so plain conversational replies stay NULL rather than
    accumulating empty {} rows.
    """
    metadata: Dict[str, Any] = {}
    if tool_calls:
        metadata["tool_calls"] = tool_calls
    if files_changed:
        metadata["files_changed"] = files_changed
    if file_changes:
        metadata["file_changes"] = file_changes
    if plan:
        metadata["plan"] = plan
    if usage:
        metadata["usage"] = usage
    if dispatched_tasks:
        metadata["dispatched_tasks"] = dispatched_tasks
    if question:
        metadata["question"] = question
    return metadata or None


def question_details(context) -> Optional[Dict[str, Any]]:
    """The choices and sketch an ask_user call attached to the run's question.

    None when the run did not end on a question, or the question came bare.
    Stored on the reply (metadata.question) so the transcript can offer the
    choices as buttons, and on a thread's question check-in.
    """
    if not context or not (getattr(context, 'pending_question', None) or '').strip():
        return None
    details = getattr(context, 'pending_question_details', None) or {}
    return dict(details) or None


# How a stored subagent report reads back to the lead model. The stored text
# is the subagent's own words to the user; this says whose words they are and
# what state the work is in, so the lead neither claims them nor loses them.
_TASK_REPORT_LABELS = {
    'done': 'finished and applied its work',
    'ready': 'finished; its work is waiting for the user to review',
    'question': 'stopped to ask the user a question',
    'error': 'stopped before finishing',
}


# What the main thread's queue says about a subagent whose run was cut off
# rather than ending on its own — the connection to it dropped (a reload, a
# closed tab, a network blip) before it could sign off. Written for the owner:
# what happened to their app (nothing), and what to do (try it again).
TASK_INTERRUPTED_NOTE = (
    "This thread was cut off before it finished — the connection to its run "
    "dropped, so it never got to sign off. Nothing it started has been added "
    "to the app. Try it again to pick the job back up."
)


def _label_task_report(message) -> str:
    """A message's content as the lead model should read it.

    Plain messages pass through untouched; a subagent's report is prefixed with
    who it came from and where that work stands.
    """
    metadata = message.metadata if isinstance(message.metadata, dict) else None
    report = (metadata or {}).get('task_report')
    if not isinstance(report, dict):
        return message.content
    job = (report.get('goal') or report.get('title') or '').strip()
    state = _TASK_REPORT_LABELS.get(report.get('kind'), 'reported back')
    header = f"[Thread report] The thread you dispatched {state}"
    if job:
        header += f'. Its job: "{job}"'
    return f"{header}. In its own words:\n{message.content}"


@dataclass
class AgentContext:
    """Context object passed to all agents during a run."""
    user_id: int
    project_id: Optional[int] = None
    project_name: Optional[str] = None
    project_description: Optional[str] = None
    # What the founder wrote at project creation about how the app works and
    # how it should look; part of every coordinator and thread prompt.
    project_app_details: Optional[str] = None
    project_design: Optional[str] = None
    # What the user wants every change checked for (workspace settings).
    project_checks: Optional[str] = None
    project_path: Optional[str] = None
    # Root directory this run's file tools operate on: the canonical
    # project_path for chat/lead runs, the task's git worktree for
    # kind='task' runs (tools re-point the in-memory Project at it and
    # suppress the DB mirror — see tools._get_project).
    effective_project_path: Optional[str] = None
    conversation_id: Optional[int] = None
    # The conversation's role ('chat' | 'lead' | 'task') — gates the
    # delegation tools (dispatch_task on lead, ask_user on task).
    conversation_kind: Optional[str] = None
    current_file: Optional[Dict[str, Any]] = None
    # Working plan maintained by the agent via the update_plan tool
    plan: List[Dict[str, str]] = field(default_factory=list)
    # Set by a task run's ask_user tool: the question that ended the run,
    # routed into the lead thread's check-in queue instead of marking ready.
    pending_question: Optional[str] = None
    # ask_user's extras for that question: {options?: [str], visual?: str}.
    pending_question_details: Dict[str, Any] = field(default_factory=dict)
    # Tasks staged by the lead's dispatch_task tool during this run
    # ([{conversation_id, title, brief, variant_group, ...}]).
    dispatched_tasks: List[Dict[str, Any]] = field(default_factory=list)
    # Lead runs only: where each of its subagents stands, rendered into its
    # instructions (tools.lead_task_roster). Built in _prepare_run because the
    # instructions callable runs on the event loop, where the ORM may not.
    task_roster: str = ''
    # Lead runs only: the app's dev servers in one line (server_feed.summary),
    # read as the run starts.
    server_status: str = ''
    # Task runs only: how many times this run has had the preview checked.
    preview_checks: int = 0
    # Task runs only: each file the thread writes is also copied into the
    # project the preview serves, so the user and the thread see it at once
    # (live_apply). Off for drafts and the first build's pages.
    live_apply: bool = False
    # Live apply: files whose latest write didn't compile and so was kept out
    # of the app, with what the app still holds of each (the thread's last
    # copy that did go in), so its next, fixed write is still recognised as
    # its own (tools._live_start).
    live_held_back: Dict[str, Optional[bytes]] = field(default_factory=dict)
    # What each file held before this run first wrote to it (None: it was not
    # there), so the reply can show what changed (file_changes.summarize).
    file_baselines: Dict[str, Any] = field(default_factory=dict)
    # The project's shared memory, as the summary every coordinator and
    # thread prompt carries (project_memory.memory_summary). Built in
    # _prepare_run and refreshed between model turns; a run already going gets
    # a change as an added message (append_only_prompt).
    project_memory: str = ''
    # What this run's Haiku helpers (web_search, explore_project) have cost.
    # They are metered on their own; this lets the run's cost ceiling count
    # them too.
    helper_cost_usd: float = 0.0
    # First-build pages only: called with (context, path) the moment the
    # page is written and its imports resolve, before the run's merge.
    on_page_written: Optional[Any] = None


class ImagiAgentService:
    """
    Agent service for the Imagi workspace using OpenAI Agents SDK.

    A single agent (the Imagi agent) handles everything — conversation and
    file editing alike. This service owns conversation persistence, context
    construction, and the run loop around that agent.
    """

    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        reasoning_effort: Optional[str] = None,
        agent_kind: Optional[str] = None,
        service_tier: Optional[str] = None,
    ):
        """
        Initialize the agent service.

        Args:
            model: The public model id to use (default: claude-opus-5-6)
            reasoning_effort: How much reasoning the model should use
                ('low', 'medium', 'high'). None uses the model default.
            agent_kind: Run the agent in this role regardless of the
                conversation's own kind. The initial build uses it to get the
                first-build persona (INITIAL_BUILD_INSTRUCTIONS) while its
                conversation stays an ordinary kind='task' — so it keeps the
                worktree isolation, review lifecycle and check-in routing every
                other dispatched task has. None follows the conversation.
            service_tier: The OpenAI processing tier for this run ('' for
                Standard, 'fast', 'ultrafast'), saved on the conversation like
                the effort. None keeps whatever the conversation already has
                (thread runs). Ignored on a model without that tier.
        """
        self.model = model
        self.reasoning_effort = reasoning_effort
        self.last_run_timing = None
        self.agent_kind = agent_kind
        self.service_tier = service_tier
        # See AgentContext.on_page_written.
        self.on_page_written = None
        # The tier the current run asks for; set by _prepare_run.
        self._run_tier = resolve_service_tier(model, service_tier)
        # Agents cached per conversation kind: lead runs carry the delegation
        # tool, task runs carry ask_user (+ its stop behavior).
        self._agents: Dict[str, Agent] = {}
        # The kind of the conversation currently being run; set by
        # _prepare_run so the `agent` property builds the right variant.
        self._run_kind: Optional[str] = None

        # Verify API key is available
        if not ANTHROPIC_API_KEY:
            logger.warning("Anthropic API key not found - agent features may not work properly")
        if OPENAI_API_KEY:
            # Set environment variable for the agents SDK
            os.environ['OPENAI_API_KEY'] = OPENAI_API_KEY

    def _apply_reasoning_effort(self, reasoning_effort: Optional[str]) -> None:
        """Update the reasoning effort, invalidating the cached agents if it changed."""
        if reasoning_effort is not None and reasoning_effort != self.reasoning_effort:
            self.reasoning_effort = reasoning_effort
            self._agents = {}

    def _sync_reasoning_effort(self, conversation, requested: Optional[str]) -> None:
        """Save a requested effort on the conversation, or run at its saved one.

        A pinned role (the first build) sets its own effort and leaves the
        conversation's alone.
        """
        from .models_service import canonical_reasoning_effort

        if self.agent_kind is not None:
            return
        effort = canonical_reasoning_effort(requested or self.reasoning_effort)
        if effort is None:
            stored = canonical_reasoning_effort(conversation.reasoning_effort)
            if stored:
                self._apply_reasoning_effort(stored)
            return
        if conversation.reasoning_effort != effort:
            conversation.reasoning_effort = effort
            AgentConversation.objects.filter(pk=conversation.pk).update(
                reasoning_effort=effort
            )

    def _pricing_model(self, model: Optional[str] = None) -> str:
        """The id this run's tokens are priced under: the model's own, or its
        tier's pricing id when the run asks for a faster tier."""
        return pricing_model_id(model or self.model, self._run_tier)

    @property
    def agent(self) -> Agent:
        """Lazy-load the Imagi agent for the current run's conversation kind.

        _prepare_run stamps _run_kind before any caller reaches this, so the
        lead thread gets its delegation tool and task runs get ask_user;
        callers outside a run (tests, scripts) fall back to the plain agent.
        """
        kind = self._run_kind or 'chat'
        key = f'{kind}:{self._run_tier}' if self._run_tier else kind
        if key not in self._agents:
            from .coding_agent import create_coding_agent
            self._agents[key] = create_coding_agent(
                self.model, self.reasoning_effort, kind=kind, service_tier=self._run_tier
            )
        return self._agents[key]

    # -------------------------------------------------------------------------
    # Conversation Management
    # -------------------------------------------------------------------------

    def get_conversation(self, conversation_id: int, user) -> Optional[AgentConversation]:
        """Get an existing conversation by ID."""
        try:
            return get_object_or_404(AgentConversation, id=conversation_id, user=user)
        except Exception as e:
            logger.error(f"Error getting conversation {conversation_id}: {str(e)}")
            return None

    def create_conversation(
        self,
        user,
        model: str,
        system_prompt: Optional[str] = None,
        project_id: Optional[int] = None,
        title: str = "",
        kind: str = "chat",
        parent: Optional[AgentConversation] = None,
        variant_group: str = "",
    ) -> AgentConversation:
        """Create a new conversation. New tasks start awaiting work ('active')."""
        from .coding_agent import CODING_AGENT_INSTRUCTIONS

        conversation = AgentConversation.objects.create(
            user=user,
            model_name=model,
            project_id=project_id,
            mode="agent",
            title=title,
            kind=kind,
            parent=parent,
            review_status='active' if kind == 'task' else '',
            variant_group=variant_group or '',
        )

        prompt_content = system_prompt or CODING_AGENT_INSTRUCTIONS
        SystemPrompt.objects.create(
            conversation=conversation,
            content=prompt_content
        )

        return conversation

    def add_user_message(
        self,
        conversation: AgentConversation,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AgentMessage:
        """Add a user message to the conversation."""
        message = AgentMessage.objects.create(
            conversation=conversation,
            role="user",
            content=content,
            metadata=metadata,
        )
        if not conversation.title:
            conversation.title = (content or "").strip().splitlines()[0][:80]
            conversation.save(update_fields=["title", "updated_at"])
        else:
            conversation.save(update_fields=["updated_at"])
        return message

    def add_assistant_message(
        self,
        conversation: AgentConversation,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AgentMessage:
        """Add an assistant message, with optional run metadata, to the conversation."""
        return AgentMessage.objects.create(
            conversation=conversation,
            role="assistant",
            content=content,
            metadata=metadata,
        )

    def autoname_from_first_reply(
        self,
        conversation: AgentConversation,
        user_input: str,
        response_content: str,
    ) -> Optional[str]:
        """Give the thread a concise AI-generated name off its opening exchange.

        Runs once — only when the just-persisted assistant message is the
        conversation's first reply — so later turns leave the established name
        alone. Skipped for the lead thread: it is simply "the main agent" in
        the workspace and its name is never shown, so naming it would spend a
        model call on a string nobody reads. Returns the new title, or None to
        leave the provisional first-line title (set in add_user_message) in
        place.
        """
        try:
            if getattr(conversation, 'kind', 'chat') == 'lead':
                return None
            if conversation.messages.filter(role="assistant").count() != 1:
                return None
            title = generate_conversation_title(user_input, response_content)
            if not title:
                return None
            conversation.title = title
            conversation.save(update_fields=["title", "updated_at"])
            return title
        except Exception as e:
            logger.warning(f"Auto-naming conversation {conversation.id} failed: {e}")
            return None

    def _record_usage_event(
        self,
        user,
        model: Optional[str],
        usage: Optional[Dict[str, Any]],
        conversation,
    ) -> None:
        """Feed a persisted run's token usage into Payments' usage metering.

        Best-effort by contract: metering must never break message
        persistence, so every failure is swallowed after logging. Runs
        without captured usage are skipped (absent means unknown).
        """
        if not usage:
            return
        try:
            from .usage_limits import record_usage
            record_usage(
                user,
                model or self.model,
                usage.get('input_tokens'),
                usage.get('output_tokens'),
                # Absent when the model had no pricing; Payments then meters
                # the run conservatively instead of treating it as free.
                cost_usd=usage.get('cost_usd'),
                conversation_id=conversation.id if conversation else None,
            )
        except Exception as e:
            logger.warning(f"Could not record usage event: {e}")

    def build_conversation_history(self, conversation: AgentConversation) -> List[Dict[str, str]]:
        """Build conversation history for the agent, compacting when long.

        A subagent's report is stored in the main thread as an assistant
        message, because that is what it is to the user reading it. To the lead
        model it is something else — a message it did not write, about work it
        did not do — so it is labelled on the way in. Without that the lead
        reads its subagents' sign-offs as its own memories and starts claiming
        their work turn by turn; with it, the lead can answer "what did you
        change?" and know who changed it.
        """
        messages = self._forked_history(conversation)

        history_messages = AgentMessage.objects.filter(
            conversation=conversation
        ).order_by('created_at', 'id')

        for msg in history_messages:
            messages.append({
                "role": msg.role,
                "content": _label_task_report(msg)
            })

        return compact_history(messages)

    def _forked_history(self, conversation, depth: int = 0) -> List[Dict[str, str]]:
        """A forked thread's inherited context: its source's conversation up
        to the fork point (and, for a fork of a fork, that source's too).

        Referenced rather than copied, so a fork costs no storage; and since
        the whole history is compacted together, a long source costs a fork
        no more than any long thread does.
        """
        source = getattr(conversation, 'forked_from', None) if getattr(
            conversation, 'forked_from_id', None
        ) else None
        if source is None or depth >= FORK_MAX_DEPTH:
            return []
        inherited = self._forked_history(source, depth + 1)
        # No fork point: the source had said nothing yet when it was forked.
        source_messages = list(
            AgentMessage.objects.filter(
                conversation=source, id__lte=conversation.fork_point or 0,
            ).order_by('created_at', 'id')
        )
        job = (source.goal or source.title or '').strip()
        inherited.append({
            "role": "user",
            "content": (
                "[Forked thread] You start from another thread's conversation"
                + (f' ("{job}")' if job else '')
                + ". It follows as your context."
            ),
        })
        for msg in source_messages:
            inherited.append({"role": msg.role, "content": _label_task_report(msg)})

        # Where the shared part ends. Without it, a request the source was
        # still working on reads as one more thing for the fork to do.
        from .scheduling import pending_briefs_at_fork
        pending = pending_briefs_at_fork(
            conversation, '\n'.join(m.content or '' for m in source_messages)
        )
        note = (
            "[Forked thread] That is where the other thread stood when you "
            "started. It is finishing its own requests itself, in parallel, so "
            "don't do them; your job is only what comes next."
        )
        if pending:
            note += " It had also just been given:\n" + "\n\n".join(pending)
        inherited.append({"role": "user", "content": note})
        return inherited

    def get_project_info(self, project_id: Optional[int], user) -> Dict[str, Any]:
        """Get project information."""
        project_info = {
            "project_id": project_id,
            "project_name": None,
            "project_description": None,
            "project_app_details": None,
            "project_design": None,
            "project_checks": None,
            "project_path": None,
        }

        if not project_id:
            return project_info

        try:
            from apps.Imagi.ProjectManager.models import Project
            project = Project.objects.get(id=project_id, user=user)
            project_info["project_name"] = project.name
            project_info["project_description"] = getattr(project, 'description', None)
            project_info["project_app_details"] = getattr(project, 'app_details', None)
            project_info["project_design"] = getattr(project, 'design_preferences', None)
            project_info["project_checks"] = getattr(project, 'check_instructions', None)
            project_info["project_path"] = getattr(project, 'project_path', None)

            # Make sure the working copy exists on disk before the agent's
            # file tools run: on a production instance (or a fresh dev
            # environment) the files live in the database and must be
            # materialized first.
            try:
                from .project_files_service import ensure_working_copy
                if ensure_working_copy(project):
                    logger.info(f"Hydrated working copy for project {project.id} from database")
            except Exception as e:
                logger.warning(f"Could not ensure working copy for project {project_id}: {e}")
        except Exception as e:
            logger.warning(f"Could not get project info: {e}")

        return project_info

    # -------------------------------------------------------------------------
    # Main Processing
    # -------------------------------------------------------------------------

    def _run_config(self, user, model_provider=None) -> RunConfig:
        """model_provider is the run's OpenAI WebSocket provider, if any
        (see openai_transport); without one the SDK's default serves GPT runs."""
        extra: Dict[str, Any] = {}
        if model_provider is not None:
            extra["model_provider"] = model_provider
        # Made fresh for each Runner call: the filter holds that run's state.
        from .append_only_prompt import AppendOnlyPrompt
        return RunConfig(
            workflow_name="imagi_agent",
            trace_metadata={"user_id": str(user.id)},
            call_model_input_filter=AppendOnlyPrompt(),
            **extra,
        )

    def _with_head_start(self, agent, run_config, project_id, user_input):
        """The agent, answering its first request with one sent ahead.

        A first-build page's opening request can go out before its run is
        set up (head_start); this run picks that answer up when its prompt
        is the one sent.
        """
        if self.agent_kind != 'initial_build' or not isinstance(agent.model, str):
            return agent
        from . import head_start

        early = head_start.claim(project_id, user_input)
        if early is None:
            return agent
        self.last_run_timing['head_start'] = early
        inner = run_config.model_provider.get_model(agent.model)
        return agent.clone(model=head_start.HeadStartModel(inner, early))

    def _prepare_run(
        self,
        user_input: str,
        user,
        model: Optional[str] = None,
        project_id: Optional[int] = None,
        current_file: Optional[Dict[str, Any]] = None,
        conversation_id: Optional[int] = None,
        reasoning_effort: Optional[str] = None,
        run_state: Optional[Dict[str, Any]] = None,
    ):
        """Resolve the conversation, context and input messages for a run.

        Shared by the blocking and streaming paths. Every database access for a
        run happens here, so the streaming path can perform it in one hop off
        the event loop. ``run_state`` (when given) is filled with the resolved
        conversation before the run marker commits, so a caller whose await was
        cancelled mid-prepare can still clear the marker in its cleanup.
        """
        model = model or self.model
        self._apply_reasoning_effort(reasoning_effort)

        # Get or create conversation
        conversation = None
        if conversation_id:
            conversation = self.get_conversation(conversation_id, user)
        if conversation is None:
            conversation = self.create_conversation(user, model, project_id=project_id)

        # Get project info (also hydrates the working copy, which must exist
        # before the worktree/checkpoint work below can snapshot it)
        project_info = self.get_project_info(project_id, user)

        # Task conversations run inside their own git worktree so parallel
        # tasks (and the lead) never trample each other's edits; every other
        # kind runs on the canonical tree. A worktree failure fails the run —
        # silently running a task on the canonical tree would break isolation.
        effective_root = project_info.get("project_path")
        if conversation.kind == 'task' and effective_root:
            effective_root = self._ensure_task_worktree(conversation, effective_root)

        # A fresh prompt reopens a task that was awaiting review ('ready'),
        # awaiting an answer ('input' — the prompt IS the answer), parked
        # after a dead run ('failed' — the prompt is the retry), or already
        # merged ('accepted' — a follow-up on finished work, which forks a
        # fresh worktree and merges again when it lands). Any pending
        # check-ins it filed are superseded by this new run: the next run end
        # files fresh ones, so stale queue entries must not linger.
        #
        # The status flip itself is committed with the run marker at the end,
        # in one save. Written here, the task would sit 'active' with no run
        # behind it for as long as the checkpoint below takes — which is the
        # exact shape of a task whose run died, and what the stranded-task
        # sweep parks as failed.
        reopen_task = (
            conversation.kind == 'task'
            and conversation.review_status in ('ready', 'input', 'failed', 'accepted')
        )
        if conversation.kind == 'task':
            self._resolve_pending_check_ins(conversation)

        # Checkpoint: capture the project state this message starts from, so
        # the workspace can offer a per-message restore point (conversation
        # and files rewind together). Runs against the effective root, so a
        # task's restore points live in its worktree. Best-effort — a
        # checkpoint failure must never block the run itself.
        user_message_metadata = None
        if effective_root:
            try:
                from .version_control_service import VersionControlService
                checkpoint = VersionControlService().ensure_checkpoint(
                    effective_root,
                    'Checkpoint before: ' + (user_input or '').strip().splitlines()[0][:60]
                )
                if checkpoint.get("success") and checkpoint.get("commit_hash"):
                    user_message_metadata = {"checkpoint": checkpoint["commit_hash"]}
            except Exception as e:
                logger.warning(f"Could not create pre-run checkpoint: {e}")

        # Add user message to conversation, stamped with its checkpoint (and
        # with whatever the caller says about it: a message the app sent is
        # shown as the app's, not the user's)
        extra_metadata = getattr(self, 'user_message_metadata', None)
        if extra_metadata:
            user_message_metadata = {**(user_message_metadata or {}), **extra_metadata}
        user_message = self.add_user_message(
            conversation, user_input, metadata=user_message_metadata
        )
        if run_state is not None:
            # Lets the stream's start event tell the client which persisted
            # message its optimistic bubble became, and its restore point.
            run_state["user_message_id"] = user_message.id
            run_state["checkpoint"] = (user_message_metadata or {}).get("checkpoint")

        context = AgentContext(
            user_id=user.id,
            project_id=project_id,
            project_name=project_info["project_name"],
            project_description=project_info["project_description"],
            project_app_details=project_info.get("project_app_details"),
            project_design=project_info.get("project_design"),
            project_checks=project_info.get("project_checks"),
            project_path=project_info["project_path"],
            effective_project_path=effective_root,
            conversation_id=conversation.id,
            conversation_kind=conversation.kind,
            current_file=current_file,
            live_apply=(
                conversation.kind == 'task'
                and not conversation.variant_group
                and self.agent_kind != 'initial_build'
            ),
        )
        context.on_page_written = self.on_page_written
        if conversation.kind in ('lead', 'task') and self.agent_kind is None:
            try:
                from .project_memory import memory_summary
                context.project_memory = memory_summary(user.id, project_id)
            except Exception as e:  # pragma: no cover - best effort
                logger.warning(f"Could not read project memory: {e}")
        if conversation.kind == 'task':
            # The schedule: the tasks this run delivers are running now.
            try:
                from .scheduling import task_run_started
                task_run_started(conversation, user_input)
            except Exception as e:  # pragma: no cover - best effort
                logger.warning(f"Could not mark thread {conversation.id}'s tasks running: {e}")
        if conversation.kind == 'lead':
            # Best-effort: a lead that cannot see its roster still works, it
            # just routes follow-ups less well.
            try:
                from .tools import lead_task_roster
                context.task_roster = lead_task_roster(conversation)
            except Exception as e:  # pragma: no cover - best effort
                logger.warning(f"Could not build the lead's subagent roster: {e}")
            try:
                from apps.Imagi.ProjectManager.models import Project
                from .server_feed import summary
                project = Project.objects.filter(id=project_id, user=user).first()
                context.server_status = summary(project) if project else ''
            except Exception as e:  # pragma: no cover - best effort
                logger.warning(f"Could not read the dev servers' state: {e}")
        # The `agent` property builds the kind-matched variant (delegation
        # tools for lead, ask_user for task) from here on. An explicit
        # agent_kind wins: it selects the persona while the conversation keeps
        # its own kind for isolation and lifecycle.
        self._run_kind = self.agent_kind or conversation.kind
        # The same for effort: what the composer sends is saved on the
        # conversation, and a run that names none (a thread the server
        # started) runs at the one saved there.
        self._sync_reasoning_effort(conversation, reasoning_effort)
        # The tier the composer sends sticks to the conversation too. A pinned
        # role (the first build) sets its own per run and leaves the
        # conversation's alone.
        if (
            self.service_tier is not None and self.agent_kind is None
            and conversation.service_tier != self.service_tier
        ):
            conversation.service_tier = self.service_tier
            AgentConversation.objects.filter(pk=conversation.pk).update(
                service_tier=self.service_tier
            )
        self._run_tier = resolve_service_tier(
            model,
            self.service_tier if self.service_tier is not None else conversation.service_tier,
        )

        # Build (compacted) conversation history, excluding the message we
        # just persisted — it is appended as the current input below.
        conversation_history = self.build_conversation_history(conversation)
        if conversation_history and conversation_history[-1]["role"] == "user" \
                and conversation_history[-1]["content"] == user_input:
            conversation_history = conversation_history[:-1]

        input_messages = list(conversation_history)
        input_messages.append({"role": "user", "content": user_input})

        if run_state is not None:
            run_state["conversation"] = conversation

        # Mark the run in flight so conversation endpoints can report
        # is_running; cleared by the caller when the run ends (readers apply
        # a staleness guard in case a crashed worker never clears it).
        # Deliberately the last work in this function: anything raising after
        # this commit — but before the caller's cleanup owns the conversation —
        # would leave the marker set and wedge the project's busy guard.
        # A staged dispatch brief is consumed by the run now firing, so it is
        # cleared in the same commit (the client echoes the brief as the
        # run's user_input).
        # A Stop aimed at an earlier run must not stop this one.
        run_fields = ["run_started_at", "cancel_requested_at"]
        conversation.cancel_requested_at = None
        if conversation.queued_prompt:
            # Only what this run delivers is consumed: a message staged for
            # the thread after its run was claimed waits for the next run.
            queued = conversation.queued_prompt
            rest = queued[len(user_input):].strip() if queued.startswith(user_input) else ''
            conversation.queued_prompt = rest
            run_fields.append("queued_prompt")
        if reopen_task:
            conversation.review_status = 'active'
            run_fields.append("review_status")
        conversation.run_started_at = timezone.now()
        conversation.save(update_fields=run_fields)

        return conversation, context, input_messages

    def _ensure_task_worktree(self, conversation, project_path: str) -> str:
        """Return the task conversation's worktree root, creating it if missing.

        Persists worktree_path on the conversation so the review endpoints
        (accept/dismiss) and cleanup can find it without recomputing.
        """
        from .version_control_service import VersionControlService

        # Task dispatch is exempt from the canonical busy guard, so a live
        # chat/lead run may have half-written edits on the canonical tree
        # right now. Snapshotting them would commit that broken intermediate
        # state as a permanent canonical commit AND fork the task from it,
        # so in that case the task forks from the last committed HEAD instead.
        snapshot_pending = not self._project_has_live_canonical_run(
            conversation.user, conversation.project_id
        )
        result = VersionControlService().create_task_worktree(
            project_path, conversation.id, snapshot_pending=snapshot_pending
        )
        if not result.get('success') or not result.get('worktree_path'):
            raise RuntimeError(
                result.get('message') or 'Could not create the task worktree'
            )
        worktree_path = result['worktree_path']
        if conversation.worktree_path != worktree_path:
            conversation.worktree_path = worktree_path
            conversation.save(update_fields=["worktree_path"])
        return worktree_path

    def _project_has_live_canonical_run(self, user, project_id) -> bool:
        """Is a run that WRITES the canonical tree in flight for this project?

        Guards the two places a task touches the shared tree: snapshotting it
        into a new worktree, and merging back into it. Scoped to the kinds that
        actually edit it — the lead thread coordinates and has no file tools, so
        a live lead run neither leaves half-written edits to snapshot nor
        anything a merge could collide with. Counting it meant a subagent that
        finished while the user was mid-sentence with the main agent silently
        lost its automatic apply.

        Delegates to the API layer's guard so the staleness window stays
        defined in one place (lazy import: views imports this module at load
        time). Best-effort — an error here must never block a task run.
        """
        if not project_id:
            return False
        try:
            from ..models import TREE_WRITING_KINDS
            from ..api.views import _project_has_running_conversation
            return _project_has_running_conversation(
                user, project_id, kinds=TREE_WRITING_KINDS
            )
        except Exception as e:  # pragma: no cover - defensive
            logger.warning(f"Could not check for a live canonical run: {e}")
            return False

    def _resolve_pending_check_ins(self, conversation) -> None:
        """Best-effort: clear a task's pending queue entries (superseded)."""
        try:
            from ..models import AgentCheckIn
            AgentCheckIn.objects.filter(
                conversation=conversation, status='pending'
            ).update(status='resolved', resolved_at=timezone.now())
        except Exception as e:  # pragma: no cover - best effort
            logger.warning(f"Could not resolve pending check-ins: {e}")

    def _file_check_in(self, conversation, kind: str, body: str, details=None) -> None:
        """Route one outcome back to the main thread: a queue card and a memory.

        The card is what the user sees — a question to answer, or simply the
        news that a subagent finished and its work is in the app. The memory is
        the same words stored in the lead conversation, which is how the main
        agent knows what its subagents did without the user having to tell it.
        Both, always: an outcome that reached only the queue leaves the lead
        answering "what changed?" with nothing, and one that reached only the
        lead's memory never reaches the user at all.

        Best-effort by contract: queueing must never fail the run whose
        outcome it reports. Any older pending entry for the same task is
        resolved first — a task holds at most one live queue slot.
        """
        if getattr(conversation, 'kind', 'chat') != 'task':
            return
        try:
            from ..models import AgentCheckIn
            self._resolve_pending_check_ins(conversation)
            AgentCheckIn.objects.create(
                user=conversation.user,
                project_id=conversation.project_id,
                conversation=conversation,
                lead=conversation.parent,
                kind=kind,
                body=(body or '').strip()[:TASK_REPORT_MAX_CHARS],
                details=details or {},
            )
        except Exception as e:  # pragma: no cover - best effort
            logger.warning(f"Could not file {kind} check-in: {e}")
        self._report_to_lead(conversation, kind, body)

    def _report_to_lead(self, conversation, kind: str, body: str) -> None:
        """Record a subagent's outcome in the lead thread's own history.

        This is the main agent's memory of work it delegated: without it the
        lead reaches the next turn with no idea what its subagents did, and
        cannot answer "what changed?" or "is that done yet?" about its own
        project. It is stored as a message in the lead conversation, and
        build_conversation_history labels it on the way into the model so the
        lead reads it as its subagent speaking rather than as its own memory.

        Deliberately NOT a second bubble in the transcript. The user already
        has one place this subagent is reported — the card the dispatch put in
        the thread, which turns into "Subagent complete" with these very words
        under it — and a message repeating that card is the same news told
        twice. The workspace filters these out of what it renders; the queue
        card is how a finish gets noticed.

        One report per subagent at a time: filing a new one deletes that task's
        previous report, so a task that reports again (a repair round, a
        question answered and the work finished) leaves the lead holding its
        latest word, not a pile of superseded status lines.

        Best-effort by contract, like the check-in it accompanies.
        """
        if getattr(conversation, 'kind', 'chat') != 'task':
            return
        lead = getattr(conversation, 'parent', None)
        # No lead thread (archived, deleted, or a task created outside one)
        # means nowhere to report; the queue still holds the decision.
        if lead is None or getattr(lead, 'kind', '') != 'lead':
            return
        text = (body or '').strip()[:TASK_REPORT_MAX_CHARS]
        if not text:
            return
        try:
            AgentMessage.objects.filter(
                conversation=lead, metadata__task_report__conversation_id=conversation.id
            ).delete()
            AgentMessage.objects.create(
                conversation=lead,
                role='assistant',
                content=text,
                metadata={
                    'task_report': {
                        'conversation_id': conversation.id,
                        'kind': kind if kind in TASK_REPORT_KINDS else 'done',
                        'title': conversation.title or '',
                        # What this subagent was asked for, in the user's own
                        # language — the report is only meaningful next to it.
                        'goal': (getattr(conversation, 'goal', '') or '')[:400],
                    }
                },
            )
            # The main thread just changed; keep it at the top of the sidebar.
            lead.save(update_fields=['updated_at'])
        except Exception as e:  # pragma: no cover - best effort
            logger.warning(f"Could not report task {conversation.id} to its lead: {e}")

    def _park_failed_task(self, conversation, note: str) -> None:
        """Route a run that died back to the main thread.

        The counterpart to _finalize_task_run for the path where there is no
        final reply to route: the run raised. (A turn-capped task takes the
        gentler _park_capped_task route instead, after its continuation
        rounds.) A task that died here has merged nothing, so leaving it at
        'active' strands it — the
        Subagents pane and its dispatch card keep reporting a run that will
        never end, its worktree is never freed, and the error queued in the
        main thread is the only trace. 'failed' says the run stopped: the card
        reports it, the worktree survives until the user dismisses the task
        (or re-prompts it, which puts it back to 'active').

        Best-effort like the check-in it files — the outcome of a failure must
        not itself fail the request handling it.
        """
        # getattr: test doubles stand in for the conversation here.
        if getattr(conversation, 'kind', 'chat') != 'task':
            return
        # accepted/dismissed are terminal: a late failure must not relabel
        # work that is already in the app, or already thrown away.
        if getattr(conversation, 'review_status', '') not in ('accepted', 'dismissed'):
            try:
                conversation.review_status = 'failed'
                conversation.save(update_fields=["review_status"])
            except Exception as e:  # pragma: no cover - best effort
                logger.warning(f"Could not park the failed task: {e}")
        self._record_task_outcome(conversation, 'failed')
        self._file_check_in(conversation, 'error', note)

    def _max_turns_for(self, conversation) -> int:
        """Agent-loop budget for one run.

        Background tasks get the larger of the two: they are given
        whole-feature work and run with nobody watching, so a cap sized for a
        conversational reply cuts them off mid-feature.
        """
        # getattr: test doubles stand in for the conversation here.
        if getattr(conversation, 'kind', 'chat') == 'task':
            return TASK_MAX_TURNS
        return MAX_AGENT_TURNS

    def _allowance_budget(self, user, budget_usd: Optional[float]):
        """A run's cost budget, capped at what is left of the weekly allowance.

        Returns (budget_usd, capped_by_allowance). The entrypoints refuse a
        run once the allowance is spent, but a run started just under it could
        otherwise spend its whole cost ceiling on top. When the allowance
        cannot be read the run keeps its own budget: the entrypoint check has
        already passed, and the per-run ceiling still bounds it.
        """
        try:
            from .usage_limits import remaining_allowance_usd
            remaining = remaining_allowance_usd(user)
        except Exception as e:  # pragma: no cover - defensive
            logger.warning(f"Could not read the usage allowance for a run budget: {e}")
            return budget_usd, False
        if remaining is None or (budget_usd and budget_usd <= remaining):
            return budget_usd, False
        # Never zero: a 0 budget reads as "no budget" to make_run_bounds_hook.
        return max(remaining, 0.01), True

    def _continuation_allowed(self, user) -> bool:
        """Whether a capped task may spend another run continuing itself.

        Continuations bypass the API entrypoint that checks the plan
        allowance, so the check happens again here — otherwise one stuck task
        could keep spending past a limit the user has already reached. Fails
        closed: if the allowance cannot be read, the task asks the user rather
        than spending on a guess.
        """
        try:
            from .usage_limits import check_usage_allowed
            allowed, _payload = check_usage_allowed(user)
            return bool(allowed)
        except Exception as e:  # pragma: no cover - defensive
            logger.warning(f"Could not check usage before continuing a task: {e}")
            return False

    def _stop_requested(self, conversation_id: int) -> bool:
        """Whether the user pressed Stop on this conversation's run."""
        try:
            return AgentConversation.objects.filter(
                id=conversation_id, cancel_requested_at__isnull=False
            ).exists()
        except Exception as e:  # pragma: no cover - defensive
            logger.warning(f"Could not read the stop flag: {e}")
            return False

    def _park_interrupted_task(self, conversation) -> None:
        """Fail a task whose run ended without reporting how.

        Skipped when the task has already been parked by someone who knows
        more — the Stop button parks it as stopped, and that is the note the
        user should read, not "cut off".
        """
        if getattr(conversation, 'kind', 'chat') != 'task':
            return
        try:
            current = AgentConversation.objects.filter(id=conversation.id).values_list(
                'review_status', flat=True
            ).first()
        except Exception:  # pragma: no cover - defensive
            current = None
        if current is not None and current != 'active':
            return
        self._park_failed_task(conversation, TASK_INTERRUPTED_NOTE)

    def _park_capped_task(self, conversation_id: int) -> None:
        """Hand a task that ran out of continuations back to the user.

        Deliberately not an auto-merge: the work is unfinished, so applying it
        would put a half-built feature in the app and drop the worktree the
        continuation needs. Parking at 'input' with a 'question' check-in
        instead means the dispatch card reads "Needs an answer from you" and
        the user's reply resumes the task in place — the same path an
        ask_user question already takes.
        """
        try:
            from ..models import AgentConversation
            conversation = AgentConversation.objects.filter(id=conversation_id).first()
            if conversation is None or conversation.kind != 'task':
                return
            conversation.review_status = 'input'
            conversation.save(update_fields=["review_status"])
            self._record_task_outcome(conversation, 'input')
            # The card names the task above this text and the thread's
            # dispatch card carries the goal, so the body says only what the
            # user has to decide.
            self._file_check_in(
                conversation, 'question',
                "I haven't finished this one yet — I stopped partway through, "
                "and the work so far is saved. Say \"keep going\" and I'll pick "
                "up where I left off, or tell me what to change."
            )
        except Exception as e:  # pragma: no cover - best effort
            logger.warning(f"Could not park a capped task for review: {e}")

    def _finalize_task_run(self, conversation, context, response_content: str) -> None:
        """Route a finished task run back to the main thread.

        Every ending arrives the same way: the subagent files a check-in, and
        the main thread renders the pending ones as a FIFO queue. The subagents
        run in parallel and land in whatever order they finish, so the first
        one done is the first one the user reads — none of them waits on the
        ones dispatched before it.

        What differs is whether the arrival asks for anything. A finished solo
        task merges into the project on its own and files a 'done' check-in:
        news to read, never an approval to give. Applying a subagent's work is
        the default — the whole point of handing the job over — so there is no
        "add this to my app?" step anywhere on this path. A run that ended on
        ask_user parks at 'input' and queues its question, which is the one
        thing a subagent may genuinely need from the user. Variant takes exist
        to be compared, so they still queue a 'ready' pick-one card; a solo
        task whose merge could not run cleanly asks about that as a question,
        because answering re-runs it and a re-run is what actually fixes it.
        Either way the task never interrupts the user directly.
        """
        # getattr: test doubles stand in for the conversation here.
        if getattr(conversation, 'kind', 'chat') == 'lead':
            # Anything from this turn later work should know goes into
            # project memory, read in the background.
            self._capture_memory(conversation)
        if getattr(conversation, 'kind', 'chat') != 'task':
            return
        question = (getattr(context, 'pending_question', None) or '').strip() if context else ''
        if question:
            self._park_task(conversation, 'input')
            self._record_task_outcome(conversation, 'input')
            self._file_check_in(
                conversation, 'question', question,
                details=question_details(context) or {},
            )
            return

        # Variants are alternatives the user asked to compare, so they wait to
        # be picked between. Everything else applies itself.
        if getattr(conversation, 'variant_group', ''):
            self._park_task(conversation, 'ready')
            self._record_task_outcome(conversation, 'input')
            self._file_check_in(conversation, 'ready', response_content)
            return

        # What the work touched, read before the merge removes the worktree:
        # the task's structured result.
        files = self._task_files(conversation)
        # _auto_apply_task sets review_status='accepted' on a clean merge and
        # hands back why it could not on anything else.
        self._last_apply_error = ''
        blocked = self._auto_apply_task(conversation)
        if not blocked:
            # Landed: the schedule records it (releasing work that waited on
            # it), and its notes for project memory are saved with it.
            self._record_task_outcome(conversation, 'done', response_content, files)
            self._land_memory(conversation)
            if getattr(conversation, 'merge_retries', 0):
                AgentConversation.objects.filter(pk=conversation.pk).update(merge_retries=0)
            # Already in the app. The check-in is how the user hears about it —
            # they read it and clear it, with nothing to decide. Any queue
            # entry an earlier run of this task left behind is stale now, and
            # _file_check_in resolves it as it files this one.
            self._file_check_in(conversation, 'done', response_content)
            return

        # Its work clashes with changes that landed while it ran. The thread
        # knows its own change best, so it reconciles the two itself first;
        # only when that fails too does the user hear about it.
        if self._last_apply_error == 'merge_conflict' and self._send_back_to_reconcile(conversation):
            return

        # Finished, but the work could not go in. That is not a "do you want
        # this?" — the user already said yes by asking for it — so it goes back
        # as a question, whose answer re-runs the subagent on the same worktree
        # and gives it the chance to put the merge right.
        logger.info(
            "Task %s finished but could not be applied: %s",
            getattr(conversation, 'id', None), blocked,
        )
        self._park_task(conversation, 'input')
        self._record_task_outcome(conversation, 'input')
        self._file_check_in(
            conversation, 'question',
            f"I finished this, but I could not put it into your app just yet — "
            f"{blocked} Say \"try again\" and I will pick it up from here, or "
            f"tell me what to change. Your app is untouched in the meantime."
        )

    def _record_task_outcome(self, conversation, outcome: str, summary: str = '', files=None) -> None:
        """Best-effort: record a run's ending on the coordinator's schedule."""
        try:
            from .scheduling import task_run_ended
            task_run_ended(conversation, outcome, summary, files)
        except Exception as e:  # pragma: no cover - best effort
            logger.warning(f"Could not record thread {getattr(conversation, 'id', None)}'s outcome: {e}")

    def _land_memory(self, conversation) -> None:
        """Best-effort: a thread's work landed, so its memory notes are saved
        and its work is read for anything else worth keeping (not for the
        first build's pages, which only build the app the user described)."""
        try:
            from .project_memory import thread_landed
            thread_landed(conversation, capture=self.agent_kind != 'initial_build')
        except Exception as e:  # pragma: no cover - best effort
            logger.warning(f"Could not save thread {getattr(conversation, 'id', None)}'s memory: {e}")

    def _capture_memory(self, conversation) -> None:
        """Best-effort: read a coordinator turn for project memory."""
        try:
            from .project_memory import schedule_capture
            schedule_capture(conversation.id)
        except Exception as e:  # pragma: no cover - best effort
            logger.warning(f"Could not capture memory for {getattr(conversation, 'id', None)}: {e}")

    def _task_files(self, conversation) -> List[str]:
        """Files a thread's worktree changed since it forked (best-effort)."""
        path = getattr(conversation, 'worktree_path', '')
        if not path:
            return []
        try:
            from .version_control_service import VersionControlService
            return VersionControlService().task_changed_files(path, conversation.id)
        except Exception as e:  # pragma: no cover - best effort
            logger.warning(f"Could not list thread files: {e}")
            return []

    def _worktree_conflict_markers(self, conversation) -> List[str]:
        """Changed files still holding merge conflict markers.

        A thread sent back to reconcile its work gets the conflicted files with
        git's markers in them; work that still has any must not reach the app.
        """
        path = getattr(conversation, 'worktree_path', '')
        if not path or not os.path.isdir(path):
            return []
        from .version_control_service import has_conflict_markers

        return [
            rel for rel in self._task_files(conversation)
            if has_conflict_markers(os.path.join(path, rel))
        ]

    def _send_back_to_reconcile(self, conversation) -> bool:
        """Hand a clashing thread what landed meanwhile, for it to reconcile.

        Merges the app as it is now into the thread's copy, leaving any
        conflicting spots marked, and stages a note telling the thread which
        files to settle. Its next run picks up from there and merges again
        when it finishes. Once per clash: a thread that comes back still
        clashing is handed to the user instead. Returns whether it was sent.
        """
        retries = getattr(conversation, 'merge_retries', 0) or 0
        if retries >= MERGE_RETRY_LIMIT:
            return False
        try:
            from ..api.views import _conversation_project
            from .scheduling import stage_on_thread
            from .version_control_service import VersionControlService

            project = _conversation_project(conversation)
            if project is None or not getattr(project, 'project_path', ''):
                return False
            merged = VersionControlService().merge_base_into_task(
                project.project_path, conversation.id
            )
            if not merged.get('success'):
                logger.warning(
                    "Could not bring the app into thread %s's copy: %s",
                    conversation.id, merged.get('message'),
                )
                return False
            conflicts = merged.get('conflicts') or []
            AgentConversation.objects.filter(pk=conversation.pk).update(
                merge_retries=retries + 1
            )
            conversation.merge_retries = retries + 1
            if conflicts:
                note = (
                    "[Reconcile] Other work landed in the app while you were on "
                    "this, and it overlaps your changes. Your copy now has both; "
                    "the overlapping spots are marked with <<<<<<<, ======= and "
                    ">>>>>>> in: " + ', '.join(conflicts[:20]) + ". Settle each "
                    "one so both changes survive, remove the markers, check the "
                    "app still works, then sign off as before."
                )
            else:
                note = (
                    "[Reconcile] Other work landed in the app while you were on "
                    "this. Your copy now includes it; check your change still "
                    "fits and works alongside it, then sign off as before."
                )
            self._park_task(conversation, 'active')
            # The task keeps running: this is the same job, finishing.
            stage_on_thread(conversation, note)
            logger.info(
                "Thread %s clashed with landed work; sent back to reconcile %s file(s)",
                conversation.id, len(conflicts),
            )
            return True
        except Exception as e:  # pragma: no cover - best effort
            logger.warning(f"Could not send thread back to reconcile: {e}")
            return False

    def _park_task(self, conversation, review_status: str) -> None:
        """Best-effort: move a task to the lifecycle state its ending calls for."""
        try:
            conversation.review_status = review_status
            conversation.save(update_fields=["review_status"])
        except Exception as e:  # pragma: no cover - best effort
            logger.warning(f"Could not update task review status: {e}")

    def _auto_apply_task(self, conversation) -> str:
        """Merge a finished solo task's worktree into the project automatically.

        Applying is the default: a subagent is handed a job precisely so its
        result goes into the app without the user having to approve it, and on
        a clean merge the task is left 'accepted' with its worktree removed.

        Returns '' when that happened, and otherwise one plain sentence saying
        what stopped it — a broken frontend import graph, an app router that
        stopped exporting its routes, a first build that dropped its links to
        the prebuilt auth pages, a live canonical run we must not merge across,
        a merge conflict, a stale base, or any git-level failure. The sentence
        is written for the business owner, because it is what the main thread
        shows them; the technical detail is logged instead.

        Best-effort by contract: it never raises, so any trouble comes back as
        a reason rather than an exception.
        """
        user = getattr(conversation, 'user', None)
        project_id = getattr(conversation, 'project_id', None)
        # The merge rewrites the canonical tree, so it must not race a chat or
        # lead run editing it — the same guard the accept endpoint applies.
        if user is not None and self._project_has_live_canonical_run(user, project_id):
            return 'something else was changing your app at the same moment.'
        if self._worktree_import_problems(conversation):
            return 'a piece of the page it built is still missing, so putting it in would have broken your site.'
        if self._worktree_router_problems(conversation):
            return 'the links between your pages came out wrong, so putting it in would have broken your site.'
        if self._worktree_sfc_problems(conversation):
            return 'a page it built has a mistake in its layout code, so putting it in would have broken your site.'
        if self._worktree_auth_link_problems(conversation):
            return 'your sign-in and sign-up links went missing from the page.'
        if self._worktree_conflict_markers(conversation):
            return 'it still has unfinished spots where its changes meet changes made meanwhile.'
        try:
            from ..api.views import _apply_task_worktree, _conversation_project
            project = _conversation_project(conversation)
            if project is None or not getattr(project, 'project_path', ''):
                return 'I could not reach your app\'s files.'
            outcome = _apply_task_worktree(conversation, project)
            if outcome.get('ok'):
                return ''
            self._last_apply_error = outcome.get('error') or ''
            logger.warning(
                "Could not merge task %s: %s (%s)",
                getattr(conversation, 'id', None),
                outcome.get('error'), outcome.get('detail'),
            )
            if outcome.get('error') == 'stale_base':
                return 'your app was rolled back to an earlier version while this was being built.'
            return 'it clashes with other changes made to your app while this was being built.'
        except Exception as e:  # pragma: no cover - best effort
            logger.warning(f"Could not auto-apply task worktree: {e}")
            return 'something went wrong while adding it.'

    def _capped_run_files(self, conversation) -> List[str]:
        """Files a capped run wrote, read back off its working tree.

        A capped run loses the SDK result object that normally reports
        files_changed, but the work itself is on disk — so the tree is the
        record. Only task runs have a worktree to read; a capped chat run
        reports nothing rather than diffing the canonical project. Best-effort:
        never raises into the capped path it is reporting on.
        """
        worktree_path = getattr(conversation, 'worktree_path', '') or ''
        if not worktree_path:
            return []
        try:
            from .version_control_service import VersionControlService
            return VersionControlService().list_worktree_changes(worktree_path)
        except Exception as e:  # pragma: no cover - best effort
            logger.warning(f"Could not list files from a capped run: {e}")
            return []

    def _worktree_import_problems(self, conversation) -> List[Dict[str, str]]:
        """Frontend imports in the task's worktree that point at missing files.

        A run cut short by its turn or cost cap routinely leaves a view or
        route referencing a component it never wrote. Merging that would take
        the project's preview down with a "Failed to resolve import" error, so
        such a task is parked for review instead of applied. Best-effort: if
        the check itself cannot run, it reports no problems rather than
        blocking an otherwise fine merge.
        """
        worktree_path = getattr(conversation, 'worktree_path', '') or ''
        if not worktree_path:
            return []
        try:
            from .frontend_integrity import find_unresolved_imports
            problems = find_unresolved_imports(worktree_path)
        except Exception as e:  # pragma: no cover - defensive
            logger.warning(f"Could not check frontend imports before applying: {e}")
            return []
        if problems:
            logger.warning(
                "Not auto-applying conversation %s: %d unresolved frontend import(s), "
                "first is %s -> %s",
                getattr(conversation, 'id', None),
                len(problems),
                problems[0]['file'],
                problems[0]['import'],
            )
        return problems

    def _worktree_sfc_problems(self, conversation) -> List[Dict[str, str]]:
        """Components the task changed that Vite would fail to compile.

        Only the task's own files are checked, so a component broken in the
        app already never holds up an unrelated thread's merge. Best-effort,
        like the checks around it.
        """
        worktree_path = getattr(conversation, 'worktree_path', '') or ''
        if not worktree_path:
            return []
        try:
            from .frontend_integrity import find_sfc_problems
            problems = find_sfc_problems(worktree_path, self._task_files(conversation))
        except Exception as e:  # pragma: no cover - defensive
            logger.warning(f"Could not compile-check components before applying: {e}")
            return []
        if problems:
            logger.warning(
                "Not auto-applying conversation %s: %d component compile error(s), "
                "first is %s: %s",
                getattr(conversation, 'id', None), len(problems),
                problems[0]['file'], problems[0]['error'],
            )
        return problems

    def _worktree_router_problems(self, conversation) -> List[Dict[str, str]]:
        """App router modules in the task's worktree that broke their contract.

        An app router that stops exporting its ``routes`` array — most often by
        being rewritten as a standalone router (``createBrowserRouter(...)``, or
        ``createRouter(...)`` on Vue) — compiles and
        type-checks cleanly, then resolves to no routes at all, so every page
        including the home page 404s. Nothing downstream would catch it, which
        is exactly why it is gated here. Best-effort, like the import check: an
        error reports no problems rather than blocking a fine merge.
        """
        worktree_path = getattr(conversation, 'worktree_path', '') or ''
        if not worktree_path:
            return []
        try:
            from .frontend_integrity import find_router_contract_problems
            problems = find_router_contract_problems(worktree_path)
        except Exception as e:  # pragma: no cover - defensive
            logger.warning(f"Could not check app routers before applying: {e}")
            return []
        if problems:
            logger.warning(
                "Not auto-applying conversation %s: %d app router(s) broke the "
                "routes contract, first is %s (%s)",
                getattr(conversation, 'id', None),
                len(problems),
                problems[0]['file'],
                problems[0]['detail'],
            )
        return problems

    def _worktree_auth_link_problems(self, conversation) -> List[Dict[str, str]]:
        """Prebuilt auth pages the first build's home page stopped linking to.

        Only the initial build is checked, and only it can be: the page it
        rewrites is the scaffold's, which ships those links, so their absence
        means the run dropped them. Later tasks restructure headers for the
        user all the time, and the same check there would fight them.

        Blocking the merge here is how the repair run gets to happen at all —
        it needs the worktree, which the merge removes. It is not the last
        word: initial_build_service ships a page that still fails this rather
        than handing the founder the untouched scaffold. Best-effort, like the
        checks above: an error reports no problems.
        """
        if self.agent_kind != 'initial_build':
            return []
        worktree_path = getattr(conversation, 'worktree_path', '') or ''
        if not worktree_path:
            return []
        try:
            from .frontend_integrity import find_auth_link_problems
            problems = find_auth_link_problems(worktree_path)
        except Exception as e:  # pragma: no cover - defensive
            logger.warning(f"Could not check auth links before applying: {e}")
            return []
        if problems:
            logger.warning(
                "Not auto-applying conversation %s yet: its home page links to "
                "neither %s",
                getattr(conversation, 'id', None),
                " nor ".join(p['path'] for p in problems),
            )
        return problems

    def _clear_run_started(self, conversation) -> None:
        """Best-effort: mark the conversation's run as finished.

        Runs from cleanup paths, so DB errors are swallowed — they must never
        mask the failure (or success) of the run itself.
        """
        try:
            conversation.run_started_at = None
            conversation.save(update_fields=["run_started_at"])
        except Exception as e:  # pragma: no cover - best effort
            logger.warning(f"Could not clear run_started_at: {e}")

    def _touch_run_started(self, conversation) -> None:
        """Best-effort heartbeat: keep the run marker fresh during long runs,
        so the staleness window can't declare a live run finished (which would
        let a second concurrent run onto the project)."""
        try:
            conversation.run_started_at = timezone.now()
            conversation.save(update_fields=["run_started_at"])
        except Exception as e:  # pragma: no cover - best effort
            logger.warning(f"Could not refresh run_started_at: {e}")

    async def process_stream(
        self,
        user_input: str,
        user,
        model: Optional[str] = None,
        project_id: Optional[int] = None,
        current_file: Optional[Dict[str, Any]] = None,
        conversation_id: Optional[int] = None,
        reasoning_effort: Optional[str] = None,
    ):
        """Run the agent to completion, yielding events as they happen.

        One client stream, but not necessarily one agent run: a background
        task that reaches its turn cap mid-work is continued here rather than
        reported as a failure. Nobody is watching a task thread, so stopping
        at the cap left its work stranded — unfinished, unmerged, and with
        nothing in the main thread the user could act on.

        Continuation rounds resume the same conversation and the same
        worktree, and are invisible to the client: their 'start' is swallowed
        (the user typed no second prompt) and their turn-cap event is held
        until the last round. A task still unfinished after
        TASK_AUTO_CONTINUE_ROUNDS — or one whose user has spent their usage
        allowance — is parked for the user instead, as a question in the main
        thread's queue.

        Chat and lead runs are unaffected: the user is sitting in front of
        those, so their cap surfaces immediately, exactly as before.
        """
        prompt = user_input
        target_id = conversation_id
        rounds_left = TASK_AUTO_CONTINUE_ROUNDS
        round_index = 0
        # One cost ceiling for the whole stream: continuation rounds draw on
        # what the earlier rounds left, so continuing can never multiply it.
        spent_usd = 0.0

        while True:
            cap_state: Dict[str, Any] = {}
            budget = (
                max(RUN_COST_CEILING_USD - spent_usd, 0.01)
                if RUN_COST_CEILING_USD else None
            )
            budget, allowance_capped = await sync_to_async(self._allowance_budget)(
                user, budget
            )
            run = self._stream_once(
                user_input=prompt,
                user=user,
                model=model,
                project_id=project_id,
                current_file=current_file,
                conversation_id=target_id,
                reasoning_effort=reasoning_effort,
                cap_state=cap_state,
                cost_budget_usd=budget,
                budget_is_allowance=allowance_capped,
            )
            try:
                async for event in run:
                    # A continuation is the same run as far as the client is
                    # concerned: a second 'start' would register a user
                    # message for a prompt the user never sent.
                    if round_index > 0 and event.get("type") == "start":
                        continue
                    yield event
            finally:
                # Closed with this generator, not whenever the garbage
                # collector gets to it: the run's own cleanup — persisting
                # the partial reply, parking an interrupted task, clearing the
                # run marker — is what turns a dropped connection into a
                # reported failure, and it has to happen now, while the
                # conversation is still being watched for exactly that.
                await run.aclose()
            spent_usd += cap_state.get("cost_usd") or 0.0

            # Only a capped *task* run lands here with anything to resume;
            # every other ending has already reported itself.
            resume_id = cap_state.get("task_conversation_id")
            if not resume_id:
                return

            if await sync_to_async(self._stop_requested)(resume_id):
                # Stopped between rounds: the cancel endpoint has already
                # parked the task and told the user.
                return

            if rounds_left > 0 and await sync_to_async(self._continuation_allowed)(user):
                rounds_left -= 1
                round_index += 1
                target_id = resume_id
                prompt = TASK_CONTINUE_PROMPT
                logger.info(
                    "Continuing capped task %s (%s round(s) left)",
                    resume_id, rounds_left,
                )
                continue

            # Out of continuations: hand it to the user as a question rather
            # than a dead error, and leave the worktree alone so their answer
            # resumes the work instead of restarting it.
            await sync_to_async(self._park_capped_task)(resume_id)
            yield {
                "type": "error",
                "code": "max_turns",
                "error": (
                    "The agent reached its turn limit before finishing. "
                    "Progress so far is saved — send a message to continue."
                ),
                "conversation_id": resume_id,
            }
            return

    async def _pump_stream_events(self, result, conversation, context, text_parts):
        """Surface one streamed agent run as client events.

        Text deltas are accumulated into text_parts as they stream. Shared by
        _stream_once's main run and the lead's dispatch-claim corrective turn,
        so both rounds stream identically — deltas, tool calls, plan redraws,
        and the task_dispatch events the client fires staged runs from.
        """
        last_heartbeat = time.monotonic()
        async for event in result.stream_events():
            if time.monotonic() - last_heartbeat >= RUN_HEARTBEAT_INTERVAL:
                last_heartbeat = time.monotonic()
                await sync_to_async(self._touch_run_started)(conversation)

            if event.type == "raw_response_event":
                data = getattr(event, 'data', None)
                if getattr(data, 'type', '') == 'response.output_text.delta':
                    delta = getattr(data, 'delta', '')
                    if delta:
                        text_parts.append(delta)
                        yield {"type": "delta", "text": delta}

            elif event.type == "run_item_stream_event":
                item = getattr(event, 'item', None)
                if getattr(item, 'type', '') == 'tool_call_item':
                    raw_item = getattr(item, 'raw_item', None)
                    name = getattr(raw_item, 'name', None)
                    if name:
                        tool_event = {"type": "tool_call", "name": name}
                        args = extract_tool_args(raw_item)
                        if args:
                            tool_event["args"] = args
                        yield tool_event
                        # The plan lives on the context and is rewritten in
                        # place, so re-send it whenever it may have changed.
                        if name == 'update_plan':
                            yield {"type": "plan", "plan": list(context.plan)}
                    elif 'web_search' in str(getattr(raw_item, 'type', '')):
                        # Hosted web-search calls have no .name attribute;
                        # surface them under a stable synthetic name.
                        yield {"type": "tool_call", "name": "web_search"}
                elif getattr(item, 'type', '') in ('tool_call_output_item', 'function_call_output'):
                    # dispatch_task staged background tasks — tell the
                    # client immediately so it can fire their runs in
                    # parallel while this (lead) run keeps streaming.
                    dispatched = extract_dispatched_tasks(getattr(item, 'output', None))
                    if dispatched:
                        yield {"type": "task_dispatch", "tasks": dispatched}

    async def _stream_once(
        self,
        user_input: str,
        user,
        model: Optional[str] = None,
        project_id: Optional[int] = None,
        current_file: Optional[Dict[str, Any]] = None,
        conversation_id: Optional[int] = None,
        reasoning_effort: Optional[str] = None,
        cap_state: Optional[Dict[str, Any]] = None,
        cost_budget_usd: Optional[float] = None,
        budget_is_allowance: bool = False,
    ):
        """One agent run, surfaced incrementally.

        Same work as process(), but streamed so the workspace can show text
        and tool activity while the run is still going. Yields dicts shaped
        {"type": ..., ...}; the terminal "done" event carries the same payload
        process() returns, so both paths agree on the contract.

        The assistant's reply is persisted even if the client disconnects
        mid-run: the agent has already edited files by then, so dropping the
        message would leave the conversation out of step with the project.

        cap_state is how a capped task run reports back to process_stream,
        which owns the decision to continue or to ask the user. Setting it
        (rather than filing a check-in here) keeps that policy in one place --
        this method never gives up on a task by itself. It also carries the
        round's spend ("cost_usd") so the stream's cost ceiling spans rounds.

        cost_budget_usd stops the run once it has spent that much; unlike a
        turn cap that is not continued automatically — the user decides.
        budget_is_allowance says that budget is what was left of the user's
        weekly allowance, so a stop is reported as the allowance running out.
        """
        conversation = None
        context = None
        result = None
        text_parts: List[str] = []
        persisted = False
        # Set once this run has reported its own ending: the done event, a
        # handled error, or a turn cap handed back to process_stream. Any
        # other way out of the generator — the client disconnecting (a
        # reload, a closed tab, a dropped connection), the awaiting task being
        # cancelled — is an ending nobody reported, and a task left that way
        # sat at 'active' with no run behind it: "starting" forever on its
        # card, with nothing the user could do about it.
        settled = False
        # Filled by _prepare_run just before it commits run_started_at: if the
        # awaiting task is cancelled (stop/tab close) while the worker thread
        # is still inside _prepare_run, the tuple assignment below never runs
        # but the marker may already be committed — cleanup resolves the
        # conversation through this holder instead.
        run_state: Dict[str, Any] = {}
        # This run's OpenAI WebSocket, opened at its first GPT model call.
        openai_provider = None

        try:
            if not project_id:
                yield {"type": "error", "error": "Project ID is required"}
                return
            if not user_input:
                yield {"type": "error", "error": "Message is required"}
                return

            conversation, context, input_messages = await sync_to_async(self._prepare_run)(
                user_input=user_input,
                user=user,
                model=model,
                project_id=project_id,
                current_file=current_file,
                conversation_id=conversation_id,
                reasoning_effort=reasoning_effort,
                run_state=run_state,
            )

            start_event = {"type": "start", "conversation_id": conversation.id}
            if run_state.get("user_message_id"):
                start_event["user_message_id"] = run_state["user_message_id"]
            if run_state.get("checkpoint"):
                start_event["checkpoint"] = run_state["checkpoint"]
            yield start_event

            run_kwargs: Dict[str, Any] = {}
            bounds_hook = make_run_bounds_hook(
                self._pricing_model(model), cost_budget_usd,
                refresh_memory=(
                    getattr(conversation, 'kind', '') in ('lead', 'task')
                    and self.agent_kind is None
                ),
            )
            if bounds_hook is not None:
                run_kwargs["hooks"] = bounds_hook

            openai_provider = websocket_provider_for(self.model)
            # run_streamed returns immediately; the run advances as events are
            # consumed. Sync function tools are dispatched to worker threads by
            # the SDK, so their ORM writes stay off this event loop.
            result = Runner.run_streamed(
                self.agent,
                input=input_messages,
                context=context,
                max_turns=self._max_turns_for(conversation),
                run_config=self._run_config(user, openai_provider),
                **run_kwargs,
            )

            async for event in self._pump_stream_events(result, conversation, context, text_parts):
                yield event

            response_content = result.final_output or "".join(text_parts)

            if lead_claims_unmade_dispatch(conversation, context, response_content):
                # The lead narrated a kickoff without calling dispatch_task, so
                # the user's request has silently gone nowhere. Give the model
                # one corrective turn to make the real call (or answer without
                # the claim); its events stream to the client like the first
                # round's, so a dispatch it makes still fires immediately.
                logger.warning(
                    "Lead conversation %s claimed a dispatch without calling "
                    "dispatch_task; running a corrective turn", conversation.id,
                )
                # The done path meters only the final result, and the retry
                # replaces it — meter the first round's spend now.
                await sync_to_async(self._record_usage_event)(
                    user, model, extract_usage(result, self._pricing_model(model)), conversation
                )
                retry_parts: List[str] = []
                result = Runner.run_streamed(
                    self.agent,
                    input=list(input_messages) + [
                        {"role": "assistant", "content": response_content},
                        {"role": "user", "content": LEAD_DISPATCH_RETRY_PROMPT},
                    ],
                    context=context,
                    max_turns=self._max_turns_for(conversation),
                    run_config=self._run_config(user, openai_provider),
                    **run_kwargs,
                )
                async for event in self._pump_stream_events(result, conversation, context, retry_parts):
                    yield event
                text_parts.extend(retry_parts)
                response_content = result.final_output or "".join(retry_parts)
                if lead_claims_unmade_dispatch(conversation, context, response_content):
                    # Still claiming with nothing behind it: persist an honest
                    # failure instead of the false promise.
                    response_content = LEAD_DISPATCH_FAILED_NOTE
                    yield {"type": "delta", "text": "\n\n" + LEAD_DISPATCH_FAILED_NOTE}

            metadata = extract_run_metadata(result)
            usage = extract_usage(result, self._pricing_model(model))
            # Read before the task run is finalized: that can merge and
            # remove the thread's copy of the project.
            file_changes = await sync_to_async(summarize_file_changes)(context)

            await sync_to_async(self.add_assistant_message)(
                conversation,
                response_content,
                build_message_metadata(
                    tool_calls=extract_tool_call_records(result),
                    files_changed=metadata["files_changed"],
                    plan=list(context.plan),
                    usage=usage,
                    dispatched_tasks=dispatch_task_refs(context.dispatched_tasks),
                    question=question_details(context),
                    file_changes=file_changes,
                ),
            )
            persisted = True
            # The final reply landed — route the task back to the main
            # thread: 'ready' for review, or 'input' + a queued question when
            # the run ended on ask_user (partial replies persisted from the
            # finally block below stay 'active').
            await sync_to_async(self._finalize_task_run)(
                conversation, context, response_content
            )
            settled = True
            await sync_to_async(self._record_usage_event)(
                user, model, usage, conversation
            )

            # Name the thread from its opening exchange (once). Emitting the
            # title before "done" lets the sidebar swap the provisional
            # first-line name for the AI one as the run wraps up.
            new_title = await sync_to_async(self.autoname_from_first_reply)(
                conversation, user_input, response_content
            )
            if new_title:
                yield {
                    "type": "title",
                    "title": new_title,
                    "conversation_id": conversation.id,
                }

            done_event = {
                "type": "done",
                "success": True,
                "response": response_content,
                "conversation_id": conversation.id,
                "files_changed": metadata["files_changed"],
                "tool_calls": metadata["tool_calls"],
                "plan": list(context.plan),
                "single_message": True,
            }
            if file_changes:
                done_event["file_changes"] = file_changes
            if usage:
                done_event["usage"] = usage
            question = question_details(context)
            if question:
                done_event["question"] = question
            if context.dispatched_tasks:
                # Backstop for the per-tool task_dispatch events above: a
                # client that missed them mid-stream can still fire the
                # staged runs off the terminal payload.
                done_event["dispatched_tasks"] = list(context.dispatched_tasks)
            yield done_event

        except MaxTurnsExceeded:
            # The run was cut off by the turn cap, not a real failure (the
            # finally block below keeps the partial reply).
            settled = True
            is_task = getattr(conversation, 'kind', 'chat') == 'task' if conversation else False
            # A task reaching its cap is routine — it continues from there —
            # so only a cap the user is actually left holding is a warning.
            (logger.info if is_task else logger.warning)(
                "Agent run hit the turn limit (%s turns)",
                self._max_turns_for(conversation),
            )
            if is_task and cap_state is not None:
                # A background task does not stop here: process_stream reads
                # this and either resumes the task or parks it for the user.
                cap_state["task_conversation_id"] = conversation.id
                return
            yield {
                "type": "error",
                "code": "max_turns",
                "error": (
                    "The agent reached its turn limit before finishing. "
                    "Progress so far is saved — send a message to continue."
                ),
                "conversation_id": conversation.id if conversation else None,
            }
        except RunBudgetExceeded as cap:
            # The safety ceiling, not a failure: everything written so far is
            # kept (the finally block saves the partial reply), and the user
            # decides whether the work is worth more.
            settled = True
            logger.warning(
                "Agent run for conversation %s stopped at its cost ceiling: %s",
                conversation.id if conversation else None, cap,
            )
            if conversation is not None and getattr(conversation, 'kind', 'chat') == 'task':
                await sync_to_async(self._park_capped_task)(conversation.id)
            if budget_is_allowance:
                # Same code and wording the entrypoints use when they refuse
                # a run, so the client shows one message for one limit.
                yield {
                    "type": "error",
                    "code": "usage_limit_exceeded",
                    "error": (
                        "This run stopped because it used the rest of your "
                        "weekly usage allowance. Progress so far is saved. "
                        "Allowance frees up as older activity ages out of the "
                        "7-day window."
                    ),
                    "conversation_id": conversation.id if conversation else None,
                }
                return
            yield {
                "type": "error",
                "code": "run_limit",
                "error": (
                    f"This run stopped after spending ${cap.budget_usd:.2f}, the "
                    "most one run may spend before checking in. Progress so far "
                    "is saved — send a message to keep going."
                ),
                "conversation_id": conversation.id if conversation else None,
            }
        except Exception as e:
            settled = True
            if is_plan_limit_error(e):
                # The person's own AI plan (ChatGPT) is at its usage limit.
                # Retrying can't help until it frees up, and the provider
                # doesn't say when, so stop, note it for the usage pop-up and
                # send them to where their plan shows it.
                model_info = get_model_by_id(model) if isinstance(model, str) else None
                model_provider = (model_info or {}).get('provider', 'openai')
                await sync_to_async(mark_plan_limit_reached)(user, model_provider)
                logger.info(
                    "Plan usage limit reached; stopped conversation %s",
                    conversation.id if conversation else None,
                )
                note = plan_limit_message(model_provider)
                if conversation is not None:
                    await sync_to_async(self._park_failed_task)(conversation, note)
                yield {
                    "type": "error",
                    "code": "plan_limit_reached",
                    "error": note,
                    "conversation_id": conversation.id if conversation else None,
                }
                return
            provider = provider_out_of_credit(e)
            if provider:
                # Not a bug and not worth retrying: every further call fails
                # the same way until the balance is topped up, so stop now and
                # say exactly why.
                logger.error(
                    "%s account is out of credit; stopped conversation %s: %s",
                    provider, conversation.id if conversation else None, e,
                )
                note = out_of_credit_message(provider)
                if conversation is not None:
                    await sync_to_async(self._park_failed_task)(conversation, note)
                yield {
                    "type": "error",
                    "code": "out_of_credit",
                    "provider": provider,
                    "error": note,
                    "conversation_id": conversation.id if conversation else None,
                }
                return
            logger.error(f"Error in imagi_agent stream: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())
            if conversation is not None:
                # Same routing for failures: a silent dead task would leave
                # the user waiting on a check-in that never comes, and a task
                # left at 'active' would keep claiming it is working.
                await sync_to_async(self._park_failed_task)(
                    conversation, f"The task hit an error: {str(e)[:500]}"
                )
            yield {
                "type": "error",
                "error": str(e),
                "conversation_id": conversation.id if conversation else None,
            }
        finally:
            # A cancel can land between _prepare_run's worker thread committing
            # run_started_at and the awaiter resuming; the holder still knows
            # the conversation in that case.
            if conversation is None:
                conversation = run_state.get("conversation")
            # Covers client disconnect (GeneratorExit) and mid-run failure:
            # keep whatever the agent already said rather than losing it.
            if conversation is not None and not persisted:
                partial = "".join(text_parts).strip()
                if partial:
                    try:
                        # The streamed result has accumulated items even when
                        # the run was cut short, so the partial reply keeps
                        # its activity metadata too (usage would be stale
                        # mid-stream, so it is deliberately omitted).
                        partial_metadata = build_message_metadata(
                            tool_calls=extract_tool_call_records(result),
                            files_changed=extract_run_metadata(result)["files_changed"],
                            file_changes=(
                                summarize_file_changes(context) if context is not None else None
                            ),
                            plan=list(context.plan) if context is not None else None,
                            # A dispatch that happened before the interruption
                            # is real — its subagents are running — so the
                            # transcript keeps their links.
                            dispatched_tasks=dispatch_task_refs(
                                context.dispatched_tasks if context is not None else None
                            ),
                        )
                        await sync_to_async(self.add_assistant_message)(
                            conversation, partial, partial_metadata
                        )
                    except Exception as e:  # pragma: no cover - best effort
                        logger.warning(f"Could not persist partial agent reply: {e}")
                # An interrupted run (stop/disconnect/turn cap) still spent
                # tokens; meter the mid-stream reading — a lower bound, which
                # is honest for the usage windows even though it stays
                # omitted from the displayed message metadata (where absent
                # means unknown).
                try:
                    interrupted_usage = extract_usage(result, self._pricing_model(model))
                except Exception:  # pragma: no cover - defensive
                    interrupted_usage = None
                if interrupted_usage:
                    await sync_to_async(self._record_usage_event)(
                        user, model, interrupted_usage, conversation
                    )
            # The round's spend, for the stream-wide cost ceiling.
            if cap_state is not None and result is not None:
                try:
                    round_usage = extract_usage(result, self._pricing_model(model)) or {}
                    cap_state["cost_usd"] = float(round_usage.get("cost_usd") or 0.0)
                except Exception:  # pragma: no cover - defensive
                    pass
            # An interrupted task fails, and says so. It is parked before the
            # run marker clears (below) so it never passes through the
            # 'active, no run' shape the stranded-task sweep looks for.
            if conversation is not None and not settled:
                await sync_to_async(self._park_interrupted_task)(conversation)
            if conversation is not None:
                await sync_to_async(self._clear_run_started)(conversation)
            await close_provider(openai_provider)

    def process(
        self,
        user_input: str,
        user,
        model: Optional[str] = None,
        project_id: Optional[int] = None,
        current_file: Optional[Dict[str, Any]] = None,
        conversation_id: Optional[int] = None,
        reasoning_effort: Optional[str] = None,
        max_turns: Optional[int] = None,
        cost_budget_usd: Optional[float] = None,
        deadline_at: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Process a message with the Imagi agent.

        The agent both chats and edits project files, deciding on its own when
        to use tools. Persists the message, builds context and (compacted)
        history, runs the agent, and returns the response plus run metadata:
        the files it changed, the tools it called, and its working plan.

        Three optional bounds stop a long run, all treated the same way:
        max_turns overrides the agent-loop cap; cost_budget_usd stops the run
        once its token cost reaches that many dollars; deadline_at (an absolute
        time.monotonic() value) stops it at a wall-clock deadline, which the
        initial build uses so the founder's wait is bounded. A run stopped by
        any of them returns success with "capped": True — the files it produced
        are already on disk.
        """
        if not project_id:
            return {"success": False, "error": "Project ID is required"}

        conversation = None
        context = None
        run_state: Dict[str, Any] = {}
        bounds_hook = None
        openai_provider = None
        try:
            if not user_input:
                return {"success": False, "error": "Message is required"}

            # Where a run's time went, read by the first build's timing line.
            self.last_run_timing = {'started': time.monotonic(), 'turns': []}
            conversation, context, input_messages = self._prepare_run(
                user_input=user_input,
                user=user,
                model=model,
                project_id=project_id,
                current_file=current_file,
                conversation_id=conversation_id,
                reasoning_effort=reasoning_effort,
                run_state=run_state,
            )
            self.last_run_timing['prepared'] = time.monotonic()

            run_kwargs: Dict[str, Any] = {}
            cost_budget_usd, _ = self._allowance_budget(user, cost_budget_usd)
            bounds_hook = make_run_bounds_hook(
                self._pricing_model(model), cost_budget_usd, deadline_at
            )
            if bounds_hook is not None:
                run_kwargs["hooks"] = bounds_hook
                self.last_run_timing['turns'] = getattr(bounds_hook, 'turns', [])

            openai_provider = websocket_provider_for(self.model)
            run_config = self._run_config(user, openai_provider)
            agent = self._with_head_start(agent=self.agent, run_config=run_config,
                                          project_id=project_id, user_input=user_input)
            result = Runner.run_sync(
                agent,
                input=input_messages,
                context=context,
                max_turns=max_turns or self._max_turns_for(conversation),
                run_config=run_config,
                **run_kwargs,
            )
            self.last_run_timing['ran'] = time.monotonic()

            response_content = result.final_output or ""

            if lead_claims_unmade_dispatch(conversation, context, response_content):
                # Same guard as the streaming path: the lead narrated a kickoff
                # it never dispatched, so give it one corrective turn to make
                # the real call or drop the claim.
                logger.warning(
                    "Lead conversation %s claimed a dispatch without calling "
                    "dispatch_task; running a corrective turn", conversation.id,
                )
                self._record_usage_event(
                    user, model, extract_usage(result, self._pricing_model(model)), conversation
                )
                result = Runner.run_sync(
                    self.agent,
                    input=list(input_messages) + [
                        {"role": "assistant", "content": response_content},
                        {"role": "user", "content": LEAD_DISPATCH_RETRY_PROMPT},
                    ],
                    context=context,
                    max_turns=max_turns or self._max_turns_for(conversation),
                    run_config=self._run_config(user, openai_provider),
                    **run_kwargs,
                )
                response_content = result.final_output or ""
                if lead_claims_unmade_dispatch(conversation, context, response_content):
                    response_content = LEAD_DISPATCH_FAILED_NOTE

            metadata = extract_run_metadata(result)
            usage = extract_usage(result, self._pricing_model(model))
            file_changes = summarize_file_changes(context)

            # Add assistant message (with run metadata) to conversation
            self.add_assistant_message(
                conversation,
                response_content,
                build_message_metadata(
                    tool_calls=extract_tool_call_records(result),
                    files_changed=metadata["files_changed"],
                    plan=list(context.plan),
                    usage=usage,
                    dispatched_tasks=dispatch_task_refs(context.dispatched_tasks),
                    question=question_details(context),
                    file_changes=file_changes,
                ),
            )
            self._finalize_task_run(conversation, context, response_content)
            self._record_usage_event(user, model, usage, conversation)

            result_payload = {
                "success": True,
                "response": response_content,
                "conversation_id": conversation.id,
                "files_changed": metadata["files_changed"],
                "tool_calls": metadata["tool_calls"],
                "plan": context.plan,
                "single_message": True,
            }
            if file_changes:
                result_payload["file_changes"] = file_changes
            if context.dispatched_tasks:
                result_payload["dispatched_tasks"] = list(context.dispatched_tasks)
            return result_payload

        except (MaxTurnsExceeded, RunBudgetExceeded, RunDeadlineExceeded) as cap:
            # The run hit one of its caps (turns, cost, or wall clock).
            # Everything the agent wrote before the cap is already on disk, so
            # surface a partial (capped) result rather than a hard failure. The
            # SDK result object is lost here, so the files it produced are read
            # back off the working tree instead.
            logger.info("Agent run capped for conversation %s: %s",
                        conversation.id if conversation else None, cap)
            if self.last_run_timing is not None:
                self.last_run_timing['ran'] = time.monotonic()
            files_changed = self._capped_run_files(conversation)
            capped_note = _capped_run_note(files_changed)
            # The SDK result that carries a run's usage is lost with the
            # exception, but the bounds hook read the aggregate after every
            # turn. Without this, a run the hook stops — the initial build,
            # on most runs — would never be metered.
            usage = usage_payload(
                getattr(bounds_hook, 'last_usage', None), self._pricing_model(model)
            )
            if conversation is not None:
                try:
                    self.add_assistant_message(
                        conversation,
                        capped_note,
                        build_message_metadata(
                            files_changed=files_changed,
                            plan=list(getattr(context, "plan", []) or []),
                            usage=usage,
                            file_changes=(
                                summarize_file_changes(context) if context is not None else None
                            ),
                        ),
                    )
                except Exception:  # pragma: no cover - best effort persistence
                    logger.warning("Could not persist capped-run note", exc_info=True)
                # A capped run is a finished run: its files are on disk, so it
                # routes back to the main thread like any other. Without this a
                # capped task would sit at 'active' forever — never applied,
                # never reviewed, and never reported to the user.
                self._finalize_task_run(conversation, context, capped_note)
                self._record_usage_event(user, model, usage, conversation)
            return {
                "success": True,
                "capped": True,
                "response": capped_note,
                "conversation_id": conversation.id if conversation else None,
                "files_changed": files_changed,
                "tool_calls": [],
                "plan": list(getattr(context, "plan", []) or []),
            }

        except Exception as e:
            logger.error(f"Error in imagi_agent run: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())
            if conversation is not None:
                self._park_failed_task(
                    conversation, f"The task hit an error: {str(e)[:500]}"
                )
            return {
                "success": False,
                "error": str(e),
                "conversation_id": conversation.id if conversation else None,
            }
        finally:
            # _prepare_run marked the run in flight; the blocking path ends
            # here (the holder covers a raise between its commit and return).
            if conversation is None:
                conversation = run_state.get("conversation")
            if conversation is not None:
                self._clear_run_started(conversation)
            close_provider_sync(openai_provider)
