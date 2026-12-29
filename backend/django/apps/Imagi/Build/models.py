"""
Models for the Build app.

Contains the builder workspace models (ProjectLayout, ProjectFile) and the
agent models (AgentConversation, SystemPrompt, AgentMessage), merged from
the former Builder and Agents sub-apps.

Every model pins `db_table` to the table name it had under its original
app label ('Builder' / 'Agents'), so merging the apps required no schema
changes on existing databases.
"""

from django.db import models
from django.contrib.auth import get_user_model
from .services.models_service import (
    get_model_choices,
    SERVICE_TIER_CHOICES,
    get_provider_choices,
    get_default_provider,
)
import logging

logger = logging.getLogger(__name__)

# A single unified agent handles all conversations now. 'chat' remains a
# valid stored value for conversations created before the modes were merged.
MODE_CHOICES = (
    ('chat', 'Chat'),
    ('agent', 'Agent'),
)

# Conversation roles in the lead-thread workspace: one persistent 'lead'
# thread per project, 'task' conversations dispatched from it (each running
# in its own git worktree), and 'chat' for legacy standalone conversations
# (every row predating the split defaults to it and renders as history).
KIND_CHOICES = (
    ('chat', 'Chat'),
    ('lead', 'Lead'),
    ('task', 'Task'),
)

# Kinds whose agent runs edit the shared canonical project tree. Task runs
# edit only their own worktree, so they sit outside the canonical busy guard.
CANONICAL_TREE_KINDS = ('chat', 'lead')

# Kinds whose runs actually WRITE to the canonical tree, and so must not race a
# merge, a restore, or another writer. Narrower than CANONICAL_TREE_KINDS on
# purpose: the lead thread coordinates and has no file-editing tools at all, so
# a live lead run leaves no half-written edits behind and nothing it does can
# collide with a merge. Only the legacy 'chat' kind still edits the tree
# directly. Guarding merges on the wider set meant a subagent that happened to
# finish while the user was mid-sentence with the main agent lost its automatic
# apply and fell back to a review card nobody asked for.
TREE_WRITING_KINDS = ('chat',)

# Review lifecycle for kind='task' conversations ('' for everything else):
# active (running/being worked) -> ready (final reply persisted, awaiting
# review) -> accepted (merged into the canonical tree) or dismissed. A task
# whose run ended on an ask_user call sits at 'input' until the user's answer
# (relayed from the lead thread) re-runs it. A run that died — an unhandled
# error, or a cap hit mid-stream — parks the task at 'failed': it wrote no
# final reply and merged nothing, so it is neither active nor reviewable, and
# it keeps its worktree until the user dismisses it or re-prompts it (which
# puts it back to 'active').
REVIEW_STATUS_CHOICES = (
    ('', 'None'),
    ('active', 'Active'),
    ('input', 'Needs input'),
    ('ready', 'Ready'),
    ('failed', 'Failed'),
    ('accepted', 'Accepted'),
    ('dismissed', 'Dismissed'),
)

# Check-in kinds: how a background task surfaces back into the lead thread's
# processing queue. Only 'question' and 'ready' ask anything of the user;
# 'done' and 'error' are there to be read and cleared.
CHECK_IN_KIND_CHOICES = (
    ('done', 'Complete'),
    ('ready', 'Ready for review'),
    ('question', 'Question'),
    ('error', 'Error'),
)

CHECK_IN_STATUS_CHOICES = (
    ('pending', 'Pending'),
    ('resolved', 'Resolved'),
)


# ---------------------------------------------------------------------------
# Builder workspace models (formerly the Builder sub-app)
# ---------------------------------------------------------------------------

class ProjectLayout(models.Model):
    """Store custom layout positions and connections for apps in a project"""
    user = models.ForeignKey(get_user_model(), on_delete=models.CASCADE, related_name="project_layouts")
    project_id = models.CharField(max_length=255)  # Project ID from ProjectManager
    layout_data = models.JSONField(default=dict)  # Stores positions and connections
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'Builder_projectlayout'
        unique_together = ['user', 'project_id']
        indexes = [
            models.Index(fields=['user', 'project_id']),
        ]

    def __str__(self):
        return f"Layout for Project {self.project_id} - User {self.user.username}"


class ProjectFile(models.Model):
    """Database copy of a single file in a user's project.

    The working copy on disk (under PROJECTS_ROOT) is the source of truth —
    dev and production both run projects from disk. These rows are a mirror
    of the disk copy, kept so project files are browsable from the Build
    module for debugging, and usable as a backup to rehydrate a working
    copy that has gone missing. Every file mutation — agent tools, builder
    API endpoints, app scaffolding — touches disk first and then writes
    through to this mirror via services.project_files_service.
    """
    project = models.ForeignKey(
        'ProjectManager.Project',
        on_delete=models.CASCADE,
        related_name='files',
    )
    path = models.CharField(max_length=500)  # project-relative, POSIX separators
    content = models.TextField(blank=True, default='')
    file_type = models.CharField(max_length=20, blank=True, default='')
    size = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'Build_projectfile'
        unique_together = ['project', 'path']
        indexes = [
            models.Index(fields=['project', 'path']),
        ]

    def __str__(self):
        return f"{self.path} (project {self.project_id})"


# ---------------------------------------------------------------------------
# Agent models (formerly the Agents sub-app)
# ---------------------------------------------------------------------------

class AgentConversation(models.Model):
    user = models.ForeignKey(get_user_model(), on_delete=models.CASCADE, related_name="agent_conversations")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    model_name = models.CharField(max_length=50, choices=get_model_choices())
    # The reasoning effort this conversation runs at, picked in its composer
    # ('' = the platform default). Saved so a thread the server starts on its
    # own runs at the effort the user chose for it.
    reasoning_effort = models.CharField(max_length=10, blank=True, default='')
    # The OpenAI processing tier this conversation runs at, picked in its
    # composer: '' (Standard), 'fast' (twice the price) or 'ultrafast' (six
    # times). Only sent to a model that offers it. Threads the coordinator
    # dispatches don't inherit it from the coordinator; they start at the
    # speed the person saved for threads (ModelDefaults), Standard otherwise.
    service_tier = models.CharField(
        max_length=10, blank=True, default='', choices=SERVICE_TIER_CHOICES
    )
    # On the coordinator only: the model and effort the threads it dispatches
    # start on, set in the workspace settings ('' = the platform default).
    # A thread keeps its own afterwards, so the user can still change one.
    thread_model_name = models.CharField(max_length=50, blank=True, default='')
    thread_reasoning_effort = models.CharField(max_length=10, blank=True, default='')
    provider = models.CharField(max_length=20, choices=get_provider_choices(), default=get_default_provider())
    project_id = models.IntegerField(null=True, blank=True)  # Store reference to ProjectManager's Project ID
    title = models.CharField(max_length=120, blank=True, default='')
    mode = models.CharField(max_length=10, choices=MODE_CHOICES, default='agent')
    kind = models.CharField(max_length=10, choices=KIND_CHOICES, default='chat')
    # Lead thread a task was dispatched from. SET_NULL: deleting the lead
    # must not cascade away task history.
    parent = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.SET_NULL, related_name='children'
    )
    review_status = models.CharField(
        max_length=10, choices=REVIEW_STATUS_CHOICES, blank=True, default=''
    )
    # Absolute path of the task's git worktree ('<project_path>--wt-<id>'),
    # set when the first task run creates it; cleared on accept/dismiss.
    worktree_path = models.CharField(max_length=500, blank=True, default='')
    # Groups best-of-N sibling tasks spawned from one prompt.
    variant_group = models.CharField(max_length=64, blank=True, default='')
    # The brief a dispatched task is waiting to run (set by the lead agent's
    # dispatch_task tool, cleared when the run actually starts). Persisted so
    # a dispatch survives a reload between creation and the run firing.
    queued_prompt = models.TextField(blank=True, default='')
    # What this task will do for the user, in their own language — written by
    # the lead at dispatch, separately from the brief. The brief is a ticket
    # for an engineer and reads like one; this is the sentence or two the main
    # thread's card shows a business owner while the work runs, and keeps
    # showing afterwards as what the subagent was asked for.
    goal = models.TextField(blank=True, default='')
    # What the subagent is about to do, in the owner's language — three to
    # five sentences the lead writes at dispatch alongside the goal. The goal
    # names the job; this describes it: what will be different in the app when
    # it is done. It is the body of the main thread's card while the run is
    # live, and the run's own sign-off takes that spot once the work lands.
    overview = models.TextField(blank=True, default='')
    archived_at = models.DateTimeField(null=True, blank=True)
    # Set when an agent run starts, cleared when it ends. Readers must treat
    # old timestamps as "not running" (staleness guard) because a crashed
    # worker never gets to clear this.
    run_started_at = models.DateTimeField(null=True, blank=True)
    # Set by the Stop button (the cancel endpoint), cleared when a run starts.
    # A run is no longer tied to the browser connection that started it, so
    # this is how a Stop reaches it: the run's watcher sees the flag and
    # cancels it, whichever server process it is running in.
    cancel_requested_at = models.DateTimeField(null=True, blank=True)
    # A forked thread: the thread whose conversation it starts from, and the
    # last message of that thread it inherits (the fork point). The fork reads
    # the source's history up to there as its own opening context, then
    # diverges; nothing after the fork flows back. SET_NULL: deleting the
    # source leaves the fork with its own messages only.
    forked_from = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.SET_NULL, related_name='forks'
    )
    fork_point = models.PositiveIntegerField(null=True, blank=True)
    # How many times in a row this thread has been sent back to reconcile its
    # work with changes that landed while it ran (a merge conflict). Reset when
    # its work merges; past the limit a conflict goes to the user instead.
    merge_retries = models.PositiveSmallIntegerField(default=0)
    # Project memory. On a thread: what it saved with remember, held until
    # its work lands in the app (discarded work takes its notes with it).
    # On a coordinator or thread: the last message the memory capture pass
    # has read, so each pass reads only what is new.
    memory_notes = models.JSONField(blank=True, default=list)
    memory_cursor = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'Agents_agentconversation'
        ordering = ['-updated_at']
        constraints = [
            # Single-lead invariant, enforced at the database so concurrent
            # creates (multi-worker gunicorn, two tabs) cannot slip a second
            # live lead past the API's check-then-create.
            models.UniqueConstraint(
                fields=['user', 'project_id'],
                condition=models.Q(kind='lead', archived_at__isnull=True),
                name='one_live_lead_per_project',
            ),
        ]

    def __str__(self):
        return f"Agent Conversation {self.id} - {self.user.username} using {self.model_name} ({self.provider})"

    @property
    def project_name(self):
        """Get the project name from the ProjectManager app"""
        if not self.project_id:
            return None

        try:
            from apps.Imagi.ProjectManager.models import Project
            project = Project.objects.filter(id=self.project_id, user=self.user).first()
            return project.name if project else None
        except Exception as e:
            logger.error(f"Error getting project name: {str(e)}")
            return None


class SystemPrompt(models.Model):
    conversation = models.OneToOneField(AgentConversation, on_delete=models.CASCADE, related_name="system_prompt")
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'Agents_systemprompt'

    def __str__(self):
        return f"System Prompt for Conversation {self.conversation.id}"


class AgentCheckIn(models.Model):
    """One item in the main thread's processing queue.

    Background task runs never interrupt the user directly: everything a
    subagent has to say on its way out comes through here, and the lead thread
    renders the pending rows as a FIFO queue the user works through one card at
    a time.

    Not every card is a decision. A subagent that finished files 'done': its
    work is already in the project, so the card exists to be read and cleared,
    never to be approved — applying a finished subagent's changes is the
    default, not a question. Only 'question' (it needs an answer to carry on)
    and 'ready' (several takes on one brief, and the user picks) actually ask
    for something; 'error' reports a run that died.

    Resolving happens when the user acts (answer/pick/clear) or when a new run
    re-drives the task.
    """
    user = models.ForeignKey(
        get_user_model(), on_delete=models.CASCADE, related_name='agent_check_ins'
    )
    project_id = models.IntegerField(null=True, blank=True)
    # The task conversation checking in. CASCADE: a deleted task takes its
    # queue entries with it.
    conversation = models.ForeignKey(
        AgentConversation, on_delete=models.CASCADE, related_name='check_ins'
    )
    # The lead thread whose queue this lands in (the task's parent at filing
    # time). SET_NULL: an archived/deleted lead must not orphan the queue —
    # pending check-ins are looked up by user+project, not by lead.
    lead = models.ForeignKey(
        AgentConversation, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='inbox_check_ins'
    )
    kind = models.CharField(max_length=10, choices=CHECK_IN_KIND_CHOICES)
    # Question text, completion summary, or error message (display-sized).
    body = models.TextField(blank=True, default='')
    # A question's extras, from ask_user: {options?: [str], visual?: '<svg…>'}
    # — choices the user can answer with in one tap, and a small sketch.
    details = models.JSONField(blank=True, default=dict)
    status = models.CharField(
        max_length=10, choices=CHECK_IN_STATUS_CHOICES, default='pending'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'Agents_agentcheckin'
        # FIFO: the queue is processed oldest-first.
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['user', 'project_id', 'status']),
        ]

    def __str__(self):
        return f"CheckIn {self.id} ({self.kind}) for conversation {self.conversation_id}"


APP_ERROR_STATUS_CHOICES = (
    ('waiting', 'Waiting for the user'),
    ('fixing', 'Being fixed'),
    ('dismissed', 'Dismissed'),
)


class AppError(models.Model):
    """One error the running app reported, and what the user decided about it.

    The workspace shows a waiting error with a Fix it button; no agent starts
    on it before that (services.app_errors). Kept so it is asked about once:
    a repeat with the same signature finds its row, and one the user dismissed
    stays dismissed, on any device and after any restart.
    """
    project = models.ForeignKey(
        'ProjectManager.Project', on_delete=models.CASCADE, related_name='app_errors'
    )
    signature = models.CharField(max_length=40)
    text = models.TextField()
    status = models.CharField(max_length=10, choices=APP_ERROR_STATUS_CHOICES, default='waiting')
    # The thread or coordinator it went to, and when.
    sent_to = models.ForeignKey(
        AgentConversation, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='app_errors'
    )
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'Build_apperror'
        constraints = [
            models.UniqueConstraint(fields=['project', 'signature'], name='one_row_per_app_error'),
        ]

    def __str__(self):
        return f"App error {self.id} ({self.status}) in project {self.project_id}"


class AgentMessage(models.Model):
    conversation = models.ForeignKey(AgentConversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10, choices=[
        ('user', 'User'),
        ('assistant', 'Assistant'),
        ('system', 'System')
    ])
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    # Structured run metadata persisted with assistant replies:
    # {tool_calls?, files_changed?, plan?, usage?} — see
    # services.base_agent.build_message_metadata. NULL for plain replies.
    metadata = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = 'Agents_agentmessage'
        ordering = ['created_at']

    def __str__(self):
        return f"{self.role.capitalize()} message in Conversation {self.conversation.id}"


class AgentRunEvent(models.Model):
    """A batch of one run's stream events, in order.

    Runs execute on the server, not in the browser that asked for them, so
    the browser watches a run rather than owning it. The events are written
    here as the run goes, which lets any tab — on any server process, after
    a reload, or after its connection dropped — follow a run live from where
    it got to. A conversation holds only its latest run's events: they are
    cleared when the next run starts.

    events is a list of the run's event dicts, each carrying its own "seq";
    seq_end is the last of them, so a watcher resuming after seq N reads the
    rows with seq_end > N.
    """
    conversation = models.ForeignKey(
        AgentConversation, on_delete=models.CASCADE, related_name="run_events"
    )
    seq_end = models.PositiveIntegerField()
    events = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'Agents_agentrunevent'
        ordering = ['id']
        indexes = [models.Index(fields=['conversation', 'seq_end'])]

    def __str__(self):
        return f"Run events up to {self.seq_end} for conversation {self.conversation_id}"


# Where the coordinator put a unit of work, and why that placement fits.
PLACEMENT_CHOICES = (
    ('new', 'New thread'),      # unrelated to anything running: in parallel
    ('append', 'Same thread'),  # needs a thread's result: serial, after it
    ('fork', 'Forked thread'),  # needs a thread's context, not its result
)

# A task's place in the schedule. 'waiting' is held back on dependencies that
# have not landed; 'blocked' is held back on one that failed or was discarded
# (it frees again if that one is retried and lands). 'queued' is staged on its
# thread and waits only for a free slot or for the thread's current run.
TASK_STATUS_CHOICES = (
    ('waiting', 'Waiting on other work'),
    ('blocked', 'Blocked'),
    ('queued', 'Queued'),
    ('running', 'Running'),
    ('input', 'Needs the user'),
    ('done', 'Done'),
    ('failed', 'Failed'),
    ('cancelled', 'Cancelled'),
)

# Statuses a task never leaves on its own.
TASK_TERMINAL_STATUSES = ('done', 'cancelled')


class ThreadTask(models.Model):
    """One unit of work the coordinator placed on a thread.

    The schedule the coordinator keeps, as rows: what the job is, which
    thread runs it, how it was placed there and why, what it waits for, and
    how it ended. Threads are where work runs (one at a time inside a thread,
    in parallel across threads); tasks are what the coordinator decided, and
    they are what make a dependency explicit — a task with depends_on stays
    off its thread until every one of those has landed in the app.

    Delivery still goes through the thread's queued_prompt (services.scheduling
    stages a task there once it is free to run), so a thread's runs, its
    worktree and its check-ins behave exactly as they did before tasks
    existed.
    """
    user = models.ForeignKey(
        get_user_model(), on_delete=models.CASCADE, related_name='thread_tasks'
    )
    project_id = models.IntegerField(null=True, blank=True)
    # The coordinator that placed it. SET_NULL: the schedule outlives a lead.
    coordinator = models.ForeignKey(
        AgentConversation, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='scheduled_tasks'
    )
    thread = models.ForeignKey(
        AgentConversation, on_delete=models.CASCADE, related_name='tasks'
    )
    brief = models.TextField()
    placement = models.CharField(max_length=10, choices=PLACEMENT_CHOICES, default='new')
    # The coordinator's one line on why it placed the work this way, for the
    # user ("Builds on the menu the other thread is adding").
    reason = models.CharField(max_length=200, blank=True, default='')
    depends_on = models.ManyToManyField(
        'self', symmetrical=False, blank=True, related_name='dependents'
    )
    status = models.CharField(max_length=10, choices=TASK_STATUS_CHOICES, default='queued')
    # How it ended, for the coordinator to read: {summary, files, outcome}.
    result = models.JSONField(blank=True, default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'Agents_threadtask'
        ordering = ['id']
        indexes = [
            models.Index(fields=['user', 'project_id', 'status']),
            models.Index(fields=['thread', 'status']),
        ]

    def __str__(self):
        return f"ThreadTask {self.id} ({self.placement}, {self.status}) on thread {self.thread_id}"


MEMORY_AUTHOR_CHOICES = (
    ('user', 'User'),
    ('coordinator', 'Coordinator'),
    ('thread', 'Thread'),
    # The capture pass: what it noticed in a coordinator turn or in a
    # thread's work as it landed.
    ('auto', 'Automatic'),
    # The daily tidy-up: merging small memories into broader ones.
    ('tidy', 'Tidy-up'),
)

# The folders a project's memories live in, in the order they are shown.
MEMORY_FOLDER_CHOICES = (
    ('app', 'About the app'),
    ('decisions', 'Decisions'),
    ('build', "How it's built"),
    ('preferences', 'How you like to work'),
)


class ProjectMemoryDocument(models.Model):
    """A project's memory, as a whole: its short summary and its state.

    The memories themselves are ProjectMemoryEntry rows, each a title and
    its details in a folder. Every coordinator and thread prompt carries the
    summary and the titles, and opens a memory's details only when it needs
    them (services/project_memory.py). The user can read and edit all of it.
    """
    user = models.ForeignKey(
        get_user_model(), on_delete=models.CASCADE, related_name='project_memory_documents'
    )
    project_id = models.IntegerField()
    # The memory as one markdown document, from before memories had titles.
    # No longer written: kept as a backup of what was moved into entries.
    content = models.TextField(blank=True, default='')
    # A few sentences on what the app is and what matters most about it,
    # kept current by the daily tidy-up; the user can edit it.
    summary = models.TextField(blank=True, default='')
    # Bumped on every write (an entry or the summary), so the workspace can
    # tell the user something new was saved, and the tidy-up can tell
    # whether anything changed since it last ran.
    version = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)
    # When the daily tidy-up last ran, and the version it left behind.
    tidied_at = models.DateTimeField(null=True, blank=True)
    tidied_version = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'Build_projectmemorydocument'
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'project_id'], name='one_memory_document_per_project'
            ),
        ]

    def __str__(self):
        return f"Memory for project {self.project_id} (v{self.version})"


class ProjectMemoryChange(models.Model):
    """One write to a project's memory: who made it and which lines it added
    or removed, so the user can see where a line came from and undo it."""
    user = models.ForeignKey(
        get_user_model(), on_delete=models.CASCADE, related_name='project_memory_changes'
    )
    project_id = models.IntegerField()
    author = models.CharField(max_length=12, choices=MEMORY_AUTHOR_CHOICES)
    # The coordinator or thread conversation it came from. SET_NULL: the
    # change's record outlives the thread.
    source = models.ForeignKey(
        AgentConversation, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='memory_changes'
    )
    # What it did, one item per memory: {'op': 'add' | 'update' | 'remove',
    # 'path', 'folder', 'title', 'body', 'kept', and for an update 'before'},
    # or {'op': 'summary', 'text', 'before'}. Each item's 'text' is what the
    # workspace shows. Changes from before memories had titles hold
    # {'op': 'add' | 'remove', 'section', 'text'}.
    lines = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    undone_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'Build_projectmemorychange'
        ordering = ['-id']
        indexes = [
            models.Index(fields=['user', 'project_id', '-id']),
        ]

    def __str__(self):
        return f"Memory change {self.id} by {self.author} for project {self.project_id}"


class ProjectMemoryEntry(models.Model):
    """One memory: a short title, its details, and the folder it lives in.

    Agents see every title (with its path, folder/slug) and open a memory's
    details only when they need them, so prompts stay small however much
    the project remembers. A kept memory is one the user wrote or asked to
    save: automatic saving and the daily tidy-up never change or remove it.
    """
    user = models.ForeignKey(
        get_user_model(), on_delete=models.CASCADE, related_name='project_memory_entries'
    )
    project_id = models.IntegerField()
    folder = models.CharField(max_length=16, choices=MEMORY_FOLDER_CHOICES, default='decisions')
    # The memory's name within its folder, from its title: folder/slug is
    # how agents open and change it.
    slug = models.SlugField(max_length=80)
    title = models.CharField(max_length=120)
    body = models.TextField(blank=True, default='')
    kept = models.BooleanField(default=False)
    # Who saved it last, and the conversation it came from.
    author = models.CharField(max_length=12, choices=MEMORY_AUTHOR_CHOICES, default='auto')
    source = models.ForeignKey(
        AgentConversation, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='memory_entries'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'Build_projectmemoryentry'
        ordering = ['id']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'project_id', 'folder', 'slug'],
                name='one_memory_per_path',
            ),
        ]
        indexes = [
            models.Index(fields=['user', 'project_id']),
        ]

    @property
    def path(self) -> str:
        return f"{self.folder}/{self.slug}"

    def __str__(self):
        return f"Memory {self.path} for project {self.project_id}"


class Deployment(models.Model):
    """A project's one-click deploy: the app put online at its own address.

    One row per project, kept up to date by deploy_service as the app goes
    online again. Which hosting provider does the work (Railway first) lives
    behind deploy_service's provider hook; this row only records what the
    workspace shows: the site name, where it stands, and the address once
    it's live.
    """

    STATUS_CHOICES = (
        ('deploying', 'Deploying'),
        ('live', 'Live'),
        ('failed', 'Failed'),
    )

    project = models.OneToOneField(
        'ProjectManager.Project',
        on_delete=models.CASCADE,
        related_name='deployment',
    )
    user = models.ForeignKey(
        get_user_model(),
        on_delete=models.CASCADE,
        related_name='deployments',
    )
    site_name = models.SlugField(max_length=40, unique=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='deploying')
    url = models.URLField(blank=True, default='')
    # Plain words for the person when it fails; never a raw provider error.
    message = models.CharField(max_length=255, blank=True, default='')
    # The provider's own ids (service, deployment), for the provider alone.
    provider = models.CharField(max_length=32, blank=True, default='')
    provider_ref = models.JSONField(blank=True, default=dict)
    started_at = models.DateTimeField(null=True, blank=True)
    live_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'{self.site_name} ({self.status})'


class ModelDefaults(models.Model):
    """The models a person's new coordinators and threads start on, set once
    for their account in Settings ("Set new default").

    One row per person, made the first time they save. Nothing running
    changes when it is saved: a coordinator reads it when it is created and
    a thread when it is dispatched, so only what starts afterwards uses it.
    Without a row, the platform defaults apply (Opus 5.6, Medium, Standard).
    """
    user = models.OneToOneField(
        get_user_model(), on_delete=models.CASCADE, related_name='model_defaults'
    )
    coordinator_model_name = models.CharField(max_length=50)
    coordinator_reasoning_effort = models.CharField(max_length=10)
    # '' (Standard) or a faster tier the model offers, such as 'fast'.
    coordinator_service_tier = models.CharField(
        max_length=10, blank=True, default='', choices=SERVICE_TIER_CHOICES
    )
    thread_model_name = models.CharField(max_length=50)
    thread_reasoning_effort = models.CharField(max_length=10)
    thread_service_tier = models.CharField(
        max_length=10, blank=True, default='', choices=SERVICE_TIER_CHOICES
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Model defaults for {self.user_id}"
