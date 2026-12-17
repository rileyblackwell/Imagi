"""
A project's shared memory: what the coordinator and every thread know.

Each thread has its own conversation and nothing else, so anything decided in
one place (something the user chose, a convention, what a finished job built)
would otherwise reach later work only if the coordinator re-wrote it into a
brief. Project memory is that shared state.

It is a set of memories, each a short title and its details, in a few fixed
folders (About the app, Decisions, How it's built, How you like to work),
plus a short summary of the project. Every coordinator and thread prompt
carries the summary and every memory's title with its path (folder/slug),
and an agent opens a memory's details with read_memory only when it needs
them. That keeps prompts small however much the project remembers. The
prompt is re-read before each model call (refresh_context), so a memory
saved mid-run reaches work already running.

It keeps itself current. After each coordinator turn, and when a thread's
work lands in the app, a capture pass on a small model reads what just
happened beside the current memories and adds, updates or removes them. The
agents also save a memory on purpose (the remember tool), and the user can
read, add, edit and remove any of it.

Once a day, when the project is in use, a tidy-up on the same small model
merges small memories into broader ones, clears out what no longer holds and
rewrites the summary, the way sleep consolidates a day into what is worth
keeping (tidy). It runs after a capture pass when a day has passed since the
last one and something was saved since; there is no scheduler to run.

A kept memory is one the user wrote or asked to save. The capture pass (and
the daily tidy-up) never change or remove it; only the user, or an agent
acting on what the user said, does.

Write discipline: the user, the coordinator and the capture pass write
directly. A thread's own notes wait on the thread until its work lands, and
its work is only captured then; work that is discarded leaves nothing behind.

Every write is recorded as a ProjectMemoryChange (who, which memories, and
what each was before), so the user can see where a memory came from and
undo it.
"""

import logging
import re
import threading
from datetime import timedelta
from typing import Any, Dict, Iterable, List, Optional, Tuple

from django.conf import settings
from django.db import close_old_connections, transaction
from django.utils import timezone
from django.utils.text import slugify

logger = logging.getLogger(__name__)

_BUILDER_SETTINGS = getattr(settings, 'IMAGI_BUILDER', {})

# The folders, in order: (path name, what the user and agents see). Fixed,
# so every agent knows where a memory goes and the user always finds the
# same shape. Mirrors models.MEMORY_FOLDER_CHOICES.
FOLDERS = (
    ('app', 'About the app'),
    ('decisions', 'Decisions'),
    ('build', "How it's built"),
    ('preferences', 'How you like to work'),
)
FOLDER_NAMES = tuple(name for name, _ in FOLDERS)
FOLDER_LABELS = dict(FOLDERS)
DEFAULT_FOLDER = 'decisions'
# Names the folders went by before (the old document's sections), and a few
# an agent may reach for.
_FOLDER_ALIASES = {
    'about the app': 'app', 'about': 'app', 'app': 'app',
    'decisions': 'decisions', 'decision': 'decisions',
    "how it's built": 'build', 'how its built': 'build', 'build': 'build', 'built': 'build',
    'how the user likes to work': 'preferences', 'how you like to work': 'preferences',
    'preferences': 'preferences', 'preference': 'preferences',
}

TITLE_MAX_CHARS = 100
BODY_MAX_CHARS = 1500
SUMMARY_MAX_CHARS = 1200
SLUG_MAX_CHARS = 60
# The titles every prompt carries, at most. Past it, kept memories and the
# most recently saved are listed and the rest are found by search.
INDEX_MAX_CHARS = 6000
# How many memories one read_memory call opens, and how many a search finds.
READ_MAX_ENTRIES = 10
SEARCH_MAX_RESULTS = 10
# A thread's notes waiting for its work to land.
MAX_THREAD_NOTES = 30
CHANGES_SHOWN = 20

# The capture pass: on by default, off with IMAGI_BUILDER['MEMORY_CAPTURE'].
CAPTURE_ENABLED = _BUILDER_SETTINGS.get('MEMORY_CAPTURE', True)
# How much of a turn it reads: the newest messages, up to this many chars.
CAPTURE_TRANSCRIPT_CHARS = 12000
CAPTURE_MESSAGE_CHARS = 2500
CAPTURE_MAX_TOKENS = 2000
# How much of the memory it reads with details; past it, titles only.
CAPTURE_MEMORY_CHARS = 16000

# The daily tidy-up: on by default, off with IMAGI_BUILDER['MEMORY_TIDY'].
TIDY_ENABLED = _BUILDER_SETTINGS.get('MEMORY_TIDY', True)
# At most once a day per project, and only when something was saved since.
TIDY_INTERVAL = timedelta(hours=24)
TIDY_MAX_TOKENS = 4000
TIDY_MEMORY_CHARS = 40000

CAPTURE_SYSTEM = """You keep the shared memory of an app being built in Imagi, where people build web apps by chatting with AI agents: a coordinator the user talks to, and threads that each do one job in the code. Every agent sees each memory's title and opens its details when it needs them, so the memory holds what later work should know and nothing else.

Each memory has a folder, a short title that says what it is about on its own, and details. Folders: app (what the app is and does), decisions (what the user decided or asked for that should keep holding), build (conventions, structure, where things live, what broke and how it was fixed), preferences (how the user likes to work).

Given the current memories and what just happened, call update_memory with the changes worth keeping. Update an existing memory (by its path) rather than adding one that overlaps it; when something new contradicts a memory, update or remove it. Write titles in plain words, under 80 characters, and put specifics in the details. Never change or remove a memory marked (kept): the user wrote or asked for it. Skip progress updates, small talk, guesses, anything already in memory, and anything that only mattered in the moment. Most turns change nothing: then send an empty list."""

CAPTURE_TOOL = {
    'name': 'update_memory',
    'description': 'Apply changes to the project memory; an empty list when nothing should change.',
    'input_schema': {
        'type': 'object',
        'properties': {
            'changes': {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'properties': {
                        'action': {'type': 'string', 'enum': ['add', 'update', 'remove']},
                        'path': {
                            'type': 'string',
                            'description': "For update and remove: the memory's path, folder/slug, exactly as listed.",
                        },
                        'folder': {'type': 'string', 'enum': list(FOLDER_NAMES)},
                        'title': {'type': 'string', 'description': 'For add, or a new title for update.'},
                        'details': {'type': 'string', 'description': 'For add, or the new details for update.'},
                    },
                    'required': ['action'],
                },
            },
        },
        'required': ['changes'],
    },
}


class MemoryConflict(Exception):
    """The user's edit was made against an older copy of the memory."""


# --- Small helpers ----------------------------------------------------------------

_BULLET_RE = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s+')


def _norm(text: str) -> str:
    """Text as compared: no bullet, one space, any case, no end stop."""
    text = _BULLET_RE.sub('', str(text or ''))
    return ' '.join(text.split()).lower().rstrip('.…').strip()


def folder_for(name: Optional[str]) -> str:
    """The folder a name means (its path name or label, any case), else the default."""
    wanted = ' '.join(str(name or '').split()).lower().replace('\u2019', "'").strip('/')
    return _FOLDER_ALIASES.get(wanted, DEFAULT_FOLDER)


def _clean_title(text: str) -> str:
    text = ' '.join(_BULLET_RE.sub('', str(text or '')).split())
    if not text:
        raise ValueError("A memory needs a title")
    if len(text) > TITLE_MAX_CHARS:
        text = text[:TITLE_MAX_CHARS - 1].rstrip() + '…'
    return text


def _clean_body(text: Optional[str]) -> str:
    return str(text or '').replace('\r\n', '\n').strip()[:BODY_MAX_CHARS]


def title_from_line(line: str) -> Tuple[str, str]:
    """(title, details) for a one-line fact: a short line is its own title;
    a long one is titled by its first clause, with the whole line as its
    details. For memories saved as plain lines, and for moving the old
    one-document memory into titled memories (migration 0032 keeps a copy)."""
    line = ' '.join(_BULLET_RE.sub('', str(line or '')).split())
    if len(line) <= TITLE_MAX_CHARS:
        return line, ''
    head = line[:90]
    for mark in ('. ', ': ', '; ', ', '):
        cut = head.find(mark)
        if cut >= 20:
            return head[:cut].rstrip('.'), line
    cut = head.rfind(' ')
    return (head[:cut] if cut >= 20 else head).rstrip() + '…', line


def _slug_base(title: str) -> str:
    base = slugify(title)[:SLUG_MAX_CHARS].strip('-')
    return base or 'memory'


def _unique_slug(user_id, project_id, folder: str, title: str, exclude_id=None) -> str:
    from ..models import ProjectMemoryEntry

    base = _slug_base(title)
    taken = set(
        ProjectMemoryEntry.objects.filter(
            user_id=user_id, project_id=project_id, folder=folder, slug__startswith=base,
        ).exclude(id=exclude_id).values_list('slug', flat=True)
    )
    slug, n = base, 2
    while slug in taken:
        slug = f"{base[:SLUG_MAX_CHARS - 4]}-{n}"
        n += 1
    return slug


def _snapshot(entry) -> Dict[str, Any]:
    return {
        'path': entry.path,
        'folder': entry.folder,
        'title': entry.title,
        'body': entry.body,
        'kept': entry.kept,
    }


def _entries(user_id, project_id):
    from ..models import ProjectMemoryEntry

    return ProjectMemoryEntry.objects.filter(user_id=user_id, project_id=project_id)


def _ordered(entries) -> List[Any]:
    """By folder, then oldest first."""
    order = {name: i for i, name in enumerate(FOLDER_NAMES)}
    return sorted(entries, key=lambda e: (order.get(e.folder, len(order)), e.id))


def _find(user_id, project_id, ref: str):
    """The memory a reference names: its path, else its exact title, else
    the one memory whose title contains it. None when nothing (or more than
    one) matches."""
    ref = str(ref or '').strip()
    if not ref:
        return None
    rows = list(_entries(user_id, project_id))
    if '/' in ref:
        folder, _, slug = ref.strip('/').partition('/')
        for entry in rows:
            if entry.folder == folder_for(folder) and entry.slug == slug.strip():
                return entry
    wanted = _norm(ref)
    exact = [e for e in rows if _norm(e.title) == wanted]
    if len(exact) == 1:
        return exact[0]
    partial = [e for e in rows if wanted and wanted in _norm(e.title)]
    return partial[0] if len(partial) == 1 else None


# --- Reading and writing --------------------------------------------------------

def _document(user_id, project_id, lock: bool = False):
    from ..models import ProjectMemoryDocument

    rows = ProjectMemoryDocument.objects
    if lock:
        rows = rows.select_for_update()
    doc = rows.filter(user_id=user_id, project_id=project_id).first()
    if doc is None and lock:
        ProjectMemoryDocument.objects.get_or_create(user_id=user_id, project_id=project_id)
        doc = ProjectMemoryDocument.objects.select_for_update().get(
            user_id=user_id, project_id=project_id,
        )
    return doc


def _protected(entry, author: str) -> bool:
    """A kept memory is changed only by the user or an agent's own save."""
    return entry.kept and author in ('auto', 'tidy')


def _wants_kept(change: Dict[str, Any], author: str, user_asked: bool) -> bool:
    """Whether a change saves a kept memory: anything the user writes (unless
    they say otherwise), and an agent's save of what the user asked for.
    Automatic saving and the tidy-up never do."""
    if author == 'user':
        return bool(change.get('kept', True))
    if author in ('auto', 'tidy'):
        return False
    return bool(change.get('kept')) or user_asked


def _apply_one(user_id, project_id, change: Dict[str, Any], author: str, source,
               user_asked: bool) -> Optional[Dict[str, Any]]:
    """Apply one change; return what it did, or None when it did nothing."""
    from ..models import ProjectMemoryEntry

    op = (change.get('action') or change.get('op') or '').strip()
    kept = _wants_kept(change, author, user_asked)
    details_given = 'details' in change or 'body' in change
    details = _clean_body(change.get('details', change.get('body')))

    if op == 'add':
        if change.get('title'):
            title = _clean_title(change['title'])
        else:
            # A plain line: a long one keeps the whole line as its details.
            title, line_details = title_from_line(change.get('text'))
            title = _clean_title(title)
            details = details or line_details
        folder = folder_for(change.get('folder') or change.get('section'))
        # The same title anywhere is the same memory: update it instead.
        same = [e for e in _entries(user_id, project_id) if _norm(e.title) == _norm(title)]
        if same:
            entry = same[0]
            if _protected(entry, author):
                return None
            fields: Dict[str, Any] = {}
            if details and _norm(details) != _norm(entry.body):
                fields['body'] = details
            if kept and not entry.kept:
                fields['kept'] = True
            return _update(entry, fields, author, source) if fields else None
        entry = ProjectMemoryEntry.objects.create(
            user_id=user_id, project_id=project_id, folder=folder,
            slug=_unique_slug(user_id, project_id, folder, title),
            title=title, body=details, kept=kept, author=author, source=source,
        )
        return {'op': 'add', **_snapshot(entry), 'text': entry.title}

    if op == 'update':
        entry = _find(user_id, project_id, change.get('path') or '')
        if entry is None:
            if change.get('title'):
                return _apply_one(user_id, project_id, {**change, 'action': 'add'},
                                  author, source, user_asked)
            return None
        if _protected(entry, author):
            return None
        fields = {}
        if change.get('title'):
            fields['title'] = _clean_title(change['title'])
        if details_given:
            fields['body'] = details
        if change.get('folder'):
            fields['folder'] = folder_for(change['folder'])
        if author == 'user' and 'kept' in change:
            fields['kept'] = bool(change['kept'])
        elif kept:
            fields['kept'] = True
        return _update(entry, fields, author, source)

    if op == 'remove':
        ref = change.get('path') or change.get('title') or change.get('text') or ''
        entry = _find(user_id, project_id, ref)
        if entry is None and change.get('text'):
            # A line from before memories had titles: its details may hold it.
            wanted = _norm(change['text'])
            matches = [e for e in _entries(user_id, project_id)
                       if _norm(e.body) == wanted or _norm(e.title) == wanted]
            entry = matches[0] if len(matches) == 1 else None
        if entry is None or _protected(entry, author):
            return None
        done = {'op': 'remove', **_snapshot(entry), 'text': entry.title}
        entry.delete()
        return done

    if op == 'summary':
        text = str(change.get('text') or '').replace('\r\n', '\n').strip()[:SUMMARY_MAX_CHARS]
        doc = _document(user_id, project_id, lock=True)
        if text == (doc.summary or ''):
            return None
        done = {'op': 'summary', 'text': text, 'before': doc.summary or ''}
        doc.summary = text
        doc.save(update_fields=['summary', 'updated_at'])
        return done

    return None


def _update(entry, fields: Dict[str, Any], author: str, source) -> Optional[Dict[str, Any]]:
    before = _snapshot(entry)
    changed = False
    for name, value in fields.items():
        if getattr(entry, name) != value:
            setattr(entry, name, value)
            changed = True
    if not changed:
        return None
    if entry.title != before['title'] or entry.folder != before['folder']:
        entry.slug = _unique_slug(entry.user_id, entry.project_id, entry.folder,
                                  entry.title, exclude_id=entry.id)
    entry.author = author
    if source is not None:
        entry.source = source
    entry.save()
    return {'op': 'update', **_snapshot(entry), 'before': before, 'text': entry.title}


def apply_changes(user_id, project_id, changes: Iterable[Dict[str, Any]],
                  author: str, source=None, user_asked: bool = False, record: bool = True):
    """Apply add / update / remove / summary changes, atomically.

    Each change is matched against the memory as it is now, not as the
    writer saw it, so concurrent writers (the capture pass, a thread landing,
    the user) never undo one another; a change whose memory is gone is
    skipped, and the capture pass and tidy-up skip kept memories. Returns
    the recorded ProjectMemoryChange (with record=False, what was done), or
    None when nothing changed."""
    from ..models import ProjectMemoryChange

    if project_id is None:
        raise ValueError("Project memory needs a project")
    with transaction.atomic():
        # The document row is the project's lock: one writer at a time.
        doc = _document(user_id, project_id, lock=True)
        applied: List[Dict[str, Any]] = []
        for change in changes or []:
            if not isinstance(change, dict):
                continue
            try:
                done = _apply_one(user_id, project_id, change, author, source, user_asked)
            except ValueError:
                continue
            if done is not None:
                applied.append(done)
        if not applied:
            return None
        doc.version += 1
        doc.save(update_fields=['version', 'updated_at'])
        if not record:
            return applied
        return ProjectMemoryChange.objects.create(
            user_id=user_id, project_id=project_id, author=author,
            source=source, lines=applied,
        )


def remember(user_id, project_id, title: str, details: str = '', folder: Optional[str] = None,
             kept: bool = False, author: str = 'coordinator', source=None):
    """Save one memory now (or update the one with the same title)."""
    return apply_changes(
        user_id, project_id,
        [{'action': 'add', 'folder': folder, 'title': title, 'details': details, 'kept': kept}],
        author=author, source=source,
    )


def forget(user_id, project_id, ref: str, author: str = 'coordinator', source=None):
    """Remove the memory a path or title names (exactly, or the one title containing it)."""
    return apply_changes(
        user_id, project_id, [{'action': 'remove', 'path': ref}],
        author=author, source=source,
    )


def read_entries(user_id, project_id, refs: Iterable[str]) -> List[Dict[str, Any]]:
    """The memories named, with their details; a name that matches nothing
    says so, so the agent can look again."""
    found: List[Dict[str, Any]] = []
    for ref in list(refs or [])[:READ_MAX_ENTRIES]:
        entry = _find(user_id, project_id, ref)
        if entry is None:
            found.append({'path': str(ref), 'missing': True})
            continue
        found.append({
            'path': entry.path,
            'folder': FOLDER_LABELS.get(entry.folder, entry.folder),
            'title': entry.title,
            'details': entry.body or entry.title,
            'kept': entry.kept,
            'saved': entry.updated_at.date().isoformat(),
        })
    return found


def search_entries(user_id, project_id, query: str) -> List[Dict[str, Any]]:
    """Memories whose title or details hold the query's words, best first."""
    words = [w for w in re.split(r'\W+', (query or '').lower()) if len(w) > 1]
    if not words:
        return []
    scored = []
    for entry in _entries(user_id, project_id):
        title, body = entry.title.lower(), entry.body.lower()
        score = sum(3 if w in title else 1 if w in body else 0 for w in words)
        if score:
            scored.append((score, entry.updated_at.timestamp(), entry))
    scored.sort(key=lambda s: (-s[0], -s[1]))
    return [
        {'path': e.path, 'title': e.title, 'kept': e.kept}
        for _, _, e in scored[:SEARCH_MAX_RESULTS]
    ]


def _has_details(entry) -> bool:
    return bool(entry.body) and _norm(entry.body) != _norm(entry.title)


def _index_line(entry) -> str:
    more = ' …' if _has_details(entry) else ''
    kept = ' (kept)' if entry.kept else ''
    return f"- {entry.path}: {entry.title}{more}{kept}"


def memory_index(entries, max_chars: int = INDEX_MAX_CHARS) -> str:
    """Every memory's title, by folder; past max_chars, kept memories and
    the most recently saved, with a count of the rest."""
    entries = list(entries)
    lines = {e.id: _index_line(e) for e in entries}
    shown = entries
    if sum(len(line) + 1 for line in lines.values()) > max_chars:
        ranked = sorted(entries, key=lambda e: (not e.kept, -e.updated_at.timestamp()))
        shown, used = [], 0
        for entry in ranked:
            cost = len(lines[entry.id]) + 1
            if used + cost > max_chars:
                break
            shown.append(entry)
            used += cost
    parts: List[str] = []
    by_folder: Dict[str, List[Any]] = {}
    for entry in _ordered(shown):
        by_folder.setdefault(entry.folder, []).append(entry)
    for folder in FOLDER_NAMES:
        if by_folder.get(folder):
            parts.append(f"{FOLDER_LABELS[folder]} ({folder}/)")
            parts.extend(lines[e.id] for e in by_folder[folder])
    hidden = len(entries) - len(shown)
    if hidden:
        parts.append(f"({hidden} more memories not listed: find them with read_memory's search.)")
    return '\n'.join(parts)


def memory_summary(user_id, project_id) -> str:
    """The block every coordinator and thread prompt carries: the summary,
    then every memory's title. Details are opened with read_memory."""
    if project_id is None:
        return ''
    doc = _document(user_id, project_id)
    summary = (doc.summary or '').strip() if doc is not None else ''
    entries = list(_entries(user_id, project_id))
    if not summary and not entries:
        return ''
    parts = [
        "Project memory, shared by the coordinator and every thread. Below are its "
        "summary and each memory's title; open the ones that bear on your work with "
        "read_memory before relying on them. A title ending in … has more details. "
        "(kept) means the user wrote or asked for it: follow it."
    ]
    if summary:
        parts.append("Summary:\n" + summary)
    if entries:
        parts.append(memory_index(entries))
    return '\n\n'.join(parts)


def refresh_context(context) -> Optional[str]:
    """Re-read the memory onto a run's context; return it when it changed."""
    user_id = getattr(context, 'user_id', None)
    project_id = getattr(context, 'project_id', None)
    if user_id is None or project_id is None:
        return None
    try:
        fresh = memory_summary(user_id, project_id)
    except Exception as e:  # pragma: no cover - best effort
        logger.warning(f"Could not refresh project memory: {e}")
        return None
    if fresh != getattr(context, 'project_memory', ''):
        context.project_memory = fresh
        return fresh
    return None


# --- The user's own edits ---------------------------------------------------------

def _entry_for_user(user, entry_id):
    from ..models import ProjectMemoryEntry

    entry = ProjectMemoryEntry.objects.filter(id=entry_id, user=user).first()
    if entry is None:
        raise LookupError("That memory is gone")
    return entry


def add_entry(user, project_id, folder: str, title: str, body: str = ''):
    """The user's own new memory: kept, so automatic saving never changes it."""
    return apply_changes(
        user.id, project_id,
        [{'action': 'add', 'folder': folder, 'title': title, 'details': body, 'kept': True}],
        author='user',
    )


def edit_entry(user, entry_id, fields: Dict[str, Any]):
    """The user's edit of one memory. Editing makes it kept unless they say
    otherwise; `kept` alone just keeps or releases it."""
    entry = _entry_for_user(user, entry_id)
    change: Dict[str, Any] = {'action': 'update', 'path': entry.path}
    if fields.get('title') is not None:
        change['title'] = fields['title']
    if fields.get('body') is not None:
        change['details'] = fields['body']
    if fields.get('folder'):
        change['folder'] = fields['folder']
    change['kept'] = bool(fields['kept']) if 'kept' in fields else True
    return apply_changes(user.id, entry.project_id, [change], author='user')


def delete_entry(user, entry_id):
    entry = _entry_for_user(user, entry_id)
    return apply_changes(user.id, entry.project_id,
                         [{'action': 'remove', 'path': entry.path}], author='user')


def save_summary(user, project_id, text: str):
    if len(text or '') > SUMMARY_MAX_CHARS:
        raise ValueError(f"The summary is limited to {SUMMARY_MAX_CHARS:,} characters")
    return apply_changes(user.id, project_id, [{'action': 'summary', 'text': text}], author='user')


def _document_line(entry) -> str:
    body = ' '.join((entry.body or '').split())
    if not _has_details(entry):
        return entry.title
    if _norm(body).startswith(_norm(entry.title)):
        return body
    return f"{entry.title}: {body}"


def render_document(user_id, project_id) -> str:
    """The memories as one markdown document by folder, one line each.

    For the workspace's memory view from before memories had titles, which
    reads and edits the memory as a document (save_document)."""
    by_folder: Dict[str, List[Any]] = {}
    for entry in _ordered(_entries(user_id, project_id)):
        by_folder.setdefault(entry.folder, []).append(entry)
    parts = []
    for folder in FOLDER_NAMES:
        lines = [f"- {_document_line(e)}" for e in by_folder.get(folder, [])]
        parts.append('\n'.join([f"## {FOLDER_LABELS[folder]}", *lines]))
    return '\n\n'.join(parts) + '\n'


def _document_lines(content: str) -> List[Tuple[str, str]]:
    """Every line under a ## heading, as (folder, line)."""
    folder, lines = None, []
    for raw in (content or '').splitlines():
        heading = re.match(r'^##\s+(.*\S)\s*$', raw)
        if heading:
            folder = folder_for(heading.group(1))
            continue
        text = _BULLET_RE.sub('', raw).strip()
        if text and folder:
            lines.append((folder, text))
    return lines


def save_document(user_id, project_id, content: str, base_version: int,
                  base_content: Optional[str] = None):
    """The user's edit of the memory as one document (the older memory view).

    The lines they removed and added, against the copy they started from,
    are applied to the memories as they are now: a removed line removes its
    memory, an added line becomes a kept memory. When the memory changed
    since their copy and they did not send that copy, it is refused
    (MemoryConflict)."""
    doc = _document(user_id, project_id)
    version = doc.version if doc is not None else 0
    if int(base_version) != version and base_content is None:
        raise MemoryConflict()
    before = base_content if base_content is not None else render_document(user_id, project_id)
    old = {_norm(t): (f, t) for f, t in _document_lines(before)}
    new = {_norm(t): (f, t) for f, t in _document_lines(content)}
    entries = list(_entries(user_id, project_id))
    changes: List[Dict[str, Any]] = []
    for key in old:
        if key not in new:
            match = [e for e in entries if _norm(_document_line(e)) == key]
            if match:
                changes.append({'action': 'remove', 'path': match[0].path})
    for key, (folder, text) in new.items():
        if key not in old:
            changes.append({'action': 'add', 'folder': folder, 'text': text})
    if changes:
        apply_changes(user_id, project_id, changes, author='user')
    return _document(user_id, project_id)


def undo_change(change) -> None:
    """Put the memories one change touched back the way they were."""
    if change.undone_at is not None:
        raise ValueError("That change was already undone")
    inverse: List[Dict[str, Any]] = []
    for line in reversed(change.lines or []):
        op = line.get('op')
        if op == 'summary':
            inverse.append({'action': 'summary', 'text': line.get('before', '')})
        elif 'path' not in line:
            # From before memories had titles: a line added or removed.
            if op == 'add':
                inverse.append({'action': 'remove', 'text': line.get('text')})
            else:
                inverse.append({'action': 'add', 'folder': line.get('section'),
                                'text': line.get('text'), 'kept': False})
        elif op == 'add':
            inverse.append({'action': 'remove', 'path': line['path']})
        elif op == 'remove':
            inverse.append({'action': 'add', 'folder': line.get('folder'),
                            'title': line.get('title'), 'details': line.get('body', ''),
                            'kept': line.get('kept', False)})
        elif op == 'update':
            before = line.get('before') or {}
            inverse.append({'action': 'update', 'path': line['path'],
                            'title': before.get('title'), 'details': before.get('body', ''),
                            'folder': before.get('folder'), 'kept': before.get('kept', False)})
    with transaction.atomic():
        # Applied as the user, without a record of its own: the undone
        # change is the record.
        apply_changes(change.user_id, change.project_id, inverse, author='user', record=False)
        change.undone_at = timezone.now()
        change.save(update_fields=['undone_at'])


# --- Threads -------------------------------------------------------------------

def add_thread_note(thread, title: str, details: str = '', folder: Optional[str] = None,
                    kept: bool = False) -> None:
    """A thread's remember: held on the thread until its work lands."""
    from ..models import AgentConversation

    title = _clean_title(title)
    note = {'folder': folder_for(folder), 'title': title,
            'details': _clean_body(details), 'kept': bool(kept)}
    with transaction.atomic():
        row = AgentConversation.objects.select_for_update().get(pk=thread.pk)
        notes = [n for n in (row.memory_notes or [])
                 if _norm(n.get('title') or n.get('text')) != _norm(title)]
        notes.append(note)
        row.memory_notes = notes[-MAX_THREAD_NOTES:]
        row.save(update_fields=['memory_notes'])
    thread.memory_notes = row.memory_notes


def _note_change(note: Dict[str, Any]) -> Dict[str, Any]:
    if note.get('title'):
        return {'action': 'add', 'folder': note.get('folder'), 'title': note['title'],
                'details': note.get('details', ''), 'kept': note.get('kept', False)}
    # Saved before memories had titles.
    return {'action': 'add', 'folder': note.get('section'), 'text': note.get('text')}


def thread_landed(thread, capture: bool = True) -> None:
    """The thread's work is in the app: its notes are saved, and what it did
    is read for anything else worth keeping."""
    from ..models import AgentConversation

    notes = list(
        AgentConversation.objects.filter(pk=thread.pk).values_list('memory_notes', flat=True).first()
        or []
    )
    AgentConversation.objects.filter(pk=thread.pk).update(memory_notes=[])
    thread.memory_notes = []
    if notes and thread.project_id is not None:
        apply_changes(
            thread.user_id, thread.project_id, [_note_change(n) for n in notes],
            author='thread', source=thread,
        )
    if capture:
        schedule_capture(thread.pk)


def thread_discarded(thread) -> None:
    """The thread's work will never land: neither do its notes, and nothing it
    said up to now is captured later."""
    from ..models import AgentConversation

    last = thread.messages.order_by('-id').values_list('id', flat=True).first() or 0
    AgentConversation.objects.filter(pk=thread.pk).update(memory_notes=[], memory_cursor=last)
    thread.memory_notes = []


def pending_notes(user, project_id) -> List[Dict[str, Any]]:
    """Threads' notes still waiting for their work to land."""
    from ..models import AgentConversation

    rows = AgentConversation.objects.filter(
        user=user, project_id=project_id, kind='task',
    ).exclude(memory_notes=[]).order_by('id')
    return [
        {
            'thread': {'id': row.id, 'title': (row.goal or row.title or '').strip()},
            'notes': [
                {**n, 'text': n.get('title') or n.get('text') or ''} for n in row.memory_notes
            ],
        }
        for row in rows
        if row.memory_notes
    ]


# --- Automatic capture ------------------------------------------------------------

def schedule_capture(conversation_id: int) -> None:
    """Read the conversation's newest messages for memory, in the background:
    nothing the user waits on depends on it."""
    from .api_keys import read_api_key

    # Without a key there is no model to read with (the test runner drops it).
    if not CAPTURE_ENABLED or not conversation_id or not read_api_key('ANTHROPIC_KEY'):
        return

    def run():
        try:
            capture(conversation_id)
        except Exception as e:
            logger.warning(f"Memory capture for conversation {conversation_id} failed: {e}")
        try:
            # Activity is what makes a tidy-up due, so it runs from here:
            # a project nobody works on is never tidied (or billed).
            tidy_if_due(conversation_id)
        except Exception as e:
            logger.warning(f"Memory tidy-up after conversation {conversation_id} failed: {e}")
        finally:
            close_old_connections()

    threading.Thread(target=run, name=f'memory-capture-{conversation_id}', daemon=True).start()


def _turn_transcript(conversation, messages) -> str:
    """What the capture pass reads: the user's words and the agents' replies,
    newest kept when it is long. Thread reports and app errors are left to
    the threads they came from, which are captured when their work lands."""
    parts: List[str] = []
    if conversation.kind == 'task' and conversation.goal:
        parts.append(f"The thread's job: {conversation.goal.strip()}")
    # A thread's first message is the coordinator's brief, not the user.
    brief_id = (
        messages[0].id
        if conversation.kind == 'task' and conversation.memory_cursor == 0 and messages
        else None
    )
    files: List[str] = []
    for message in messages:
        metadata = message.metadata if isinstance(message.metadata, dict) else {}
        content = (message.content or '').strip()
        if not content or metadata.get('task_report') or content.startswith('[App error]'):
            continue
        if len(content) > CAPTURE_MESSAGE_CHARS:
            content = content[:CAPTURE_MESSAGE_CHARS] + ' …'
        if message.role == 'user':
            speaker = 'Brief from the coordinator' if message.id == brief_id else 'User'
        elif message.role == 'assistant':
            speaker = 'Thread' if conversation.kind == 'task' else 'Coordinator'
            for path in metadata.get('files_changed') or []:
                if isinstance(path, str) and path not in files:
                    files.append(path)
        else:
            continue
        parts.append(f"{speaker}: {content}")
    if files:
        parts.append("Files the thread changed: " + ', '.join(files[:40]))
    text = '\n\n'.join(parts)
    if len(text) > CAPTURE_TRANSCRIPT_CHARS:
        text = '…' + text[-CAPTURE_TRANSCRIPT_CHARS:]
    return text


def full_view(user_id, project_id, max_chars: int = CAPTURE_MEMORY_CHARS) -> str:
    """Every memory with its details, for the capture pass and the tidy-up;
    past max_chars, the rest by title only."""
    parts: List[str] = []
    used = 0
    for entry in _ordered(_entries(user_id, project_id)):
        kept = ' (kept)' if entry.kept else ''
        line = f"- {entry.path}{kept}: {entry.title}"
        if _has_details(entry) and used < max_chars:
            line += "\n  " + entry.body.strip().replace('\n', '\n  ')
        used += len(line) + 1
        parts.append(line)
    return '\n'.join(parts)


def _call_model(system: str, tool: Dict[str, Any], prompt: str, max_tokens: int, client=None):
    """(tool input, usage) from the memory model."""
    from .api_keys import read_api_key
    from .helper_tools import HELPER_MODEL
    from .models_service import compute_cost_usd, get_backend_model_id

    model = _BUILDER_SETTINGS.get('MEMORY_MODEL', HELPER_MODEL)
    if client is None:
        api_key = read_api_key('ANTHROPIC_KEY')
        if not api_key:
            return {}, None
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
    response = client.messages.create(
        model=get_backend_model_id(model),
        max_tokens=max_tokens,
        system=system,
        tools=[tool],
        tool_choice={'type': 'tool', 'name': tool['name']},
        messages=[{'role': 'user', 'content': prompt}],
    )
    result: Dict[str, Any] = {}
    for block in response.content or []:
        if getattr(block, 'type', '') == 'tool_use':
            raw = getattr(block, 'input', None)
            result = raw if isinstance(raw, dict) else {}
    reading = getattr(response, 'usage', None)
    cache_read = getattr(reading, 'cache_read_input_tokens', 0) or 0
    cache_write = getattr(reading, 'cache_creation_input_tokens', 0) or 0
    input_tokens = (getattr(reading, 'input_tokens', 0) or 0) + cache_read + cache_write
    output_tokens = getattr(reading, 'output_tokens', 0) or 0
    usage = {
        'model': model,
        'input_tokens': input_tokens,
        'output_tokens': output_tokens,
        'cost_usd': compute_cost_usd(model, input_tokens, output_tokens, cache_read),
    }
    return result, usage


def capture(conversation_id: int, client=None):
    """Read what is new in a coordinator chat or a landed thread and save
    what later work should know. Returns the recorded change, if any."""
    from ..models import AgentConversation

    conversation = AgentConversation.objects.filter(id=conversation_id).first()
    if conversation is None or conversation.project_id is None:
        return None
    if conversation.kind not in ('lead', 'task'):
        return None
    messages = list(
        conversation.messages.filter(id__gt=conversation.memory_cursor).order_by('id')
    )
    if not messages:
        return None
    # Claim the messages first, so two passes never read the same turn.
    claimed = AgentConversation.objects.filter(
        pk=conversation.pk, memory_cursor=conversation.memory_cursor,
    ).update(memory_cursor=messages[-1].id)
    if not claimed:
        return None
    # A coordinator turn that carried nothing from the user (a thread report,
    # an app error) has nothing of the user's to keep.
    if conversation.kind == 'lead' and not any(
        m.role == 'user' and not (m.content or '').lstrip().startswith('[App error]')
        for m in messages
    ):
        return None
    transcript = _turn_transcript(conversation, messages)
    if not transcript.strip():
        return None
    where = (
        "a thread's work that just landed in the app"
        if conversation.kind == 'task' else "the user's latest turn with the coordinator"
    )
    memory = full_view(conversation.user_id, conversation.project_id)
    result, usage = _call_model(
        CAPTURE_SYSTEM, CAPTURE_TOOL,
        (
            f"Current memories:\n<memory>\n{memory or '(none yet)'}\n</memory>\n\n"
            f"What just happened, {where}:\n<transcript>\n{transcript}\n</transcript>"
        ),
        CAPTURE_MAX_TOKENS, client=client,
    )
    if usage:
        _meter(conversation.user, usage, conversation.id)
    changes = [c for c in (result.get('changes') or []) if isinstance(c, dict)]
    if not changes:
        return None
    return apply_changes(
        conversation.user_id, conversation.project_id, changes,
        author='auto', source=conversation,
    )


def _meter(user, usage: Dict[str, Any], conversation_id=None) -> None:
    """Charge a memory pass to the user's allowance, like any helper call."""
    if not (usage.get('input_tokens') or usage.get('output_tokens')):
        return
    try:
        from .usage_limits import record_usage
        record_usage(
            user, usage['model'],
            usage['input_tokens'], usage['output_tokens'],
            cost_usd=usage.get('cost_usd'), conversation_id=conversation_id,
        )
    except Exception as e:  # metering must never fail the pass
        logger.warning(f"Could not record memory usage: {e}")


# --- The daily tidy-up ----------------------------------------------------------------

TIDY_SYSTEM = """You tidy the shared memory of an app being built in Imagi, where people build web apps by chatting with AI agents. Every agent sees each memory's title and opens its details when it needs them, so a memory that is small, repeated or out of date costs every agent attention.

Once a day you look over all of it, like sleep consolidating the day's events into what is worth knowing for good. Call tidy_memory with:
- summary: three to six plain sentences on what the app is, who it is for and what matters most about how it should be built and how the user likes to work. Write it for an agent starting work cold.
- changes: merge small memories on one subject into one broader memory (add it, then remove the ones it replaces), make vague titles clear, update details that later memories contradict, and remove memories that no longer hold or only mattered for a moment.

Keep every specific a later job could need (names, colours, numbers, file paths, the user's own words); merging must never lose one. Never change or remove a memory marked (kept): the user wrote or asked for it, and later memories should agree with it. Use the folders: app (what the app is and does), decisions (what the user decided or asked for), build (conventions, structure, fixes), preferences (how the user likes to work). When the memory is already tidy, send no changes and only the summary."""

TIDY_TOOL = {
    'name': 'tidy_memory',
    'description': 'Write the summary and the changes that tidy the project memory.',
    'input_schema': {
        'type': 'object',
        'properties': {
            'summary': {'type': 'string'},
            'changes': CAPTURE_TOOL['input_schema']['properties']['changes'],
        },
        'required': ['summary', 'changes'],
    },
}


def _tidy_due(doc, now) -> bool:
    if doc is None or doc.version <= doc.tidied_version:
        return False
    return doc.tidied_at is None or now - doc.tidied_at >= TIDY_INTERVAL


def _claim_tidy(doc, now) -> bool:
    """Mark the tidy-up as started, so concurrent passes run it once."""
    from ..models import ProjectMemoryDocument

    rows = ProjectMemoryDocument.objects.filter(pk=doc.pk)
    rows = rows.filter(tidied_at__isnull=True) if doc.tidied_at is None else rows.filter(tidied_at=doc.tidied_at)
    return bool(rows.update(tidied_at=now))


def tidy_if_due(conversation_id: int, client=None):
    """Run the project's daily tidy-up if it is due. Returns its change, if any."""
    from ..models import AgentConversation

    if not TIDY_ENABLED:
        return None
    conversation = AgentConversation.objects.filter(id=conversation_id).first()
    if conversation is None or conversation.project_id is None:
        return None
    return tidy(conversation.user_id, conversation.project_id, client=client)


def tidy(user_id, project_id, client=None, force: bool = False):
    """Merge small memories into broader ones, clear out what no longer holds,
    and rewrite the summary. Kept memories are never touched. Recorded as one
    change, so the user can undo the whole tidy-up at once."""
    from django.contrib.auth import get_user_model
    from ..models import ProjectMemoryDocument

    now = timezone.now()
    doc = ProjectMemoryDocument.objects.filter(user_id=user_id, project_id=project_id).first()
    if doc is None or not (force or _tidy_due(doc, now)):
        return None
    entries = list(_entries(user_id, project_id))
    if not entries:
        return None
    if not _claim_tidy(doc, now):
        return None
    memory = full_view(user_id, project_id, max_chars=TIDY_MEMORY_CHARS)
    current = (doc.summary or '').strip()
    try:
        result, usage = _call_model(
            TIDY_SYSTEM, TIDY_TOOL,
            (
                f"Current summary:\n<summary>\n{current or '(none yet)'}\n</summary>\n\n"
                f"All memories:\n<memory>\n{memory}\n</memory>"
            ),
            TIDY_MAX_TOKENS, client=client,
        )
    except Exception:
        # Not run after all: let the next activity try again.
        ProjectMemoryDocument.objects.filter(pk=doc.pk).update(tidied_at=doc.tidied_at)
        raise
    if usage:
        user = get_user_model().objects.filter(id=user_id).first()
        if user is not None:
            _meter(user, usage)
    changes = [c for c in (result.get('changes') or []) if isinstance(c, dict)]
    summary = str(result.get('summary') or '').strip()
    if summary:
        changes.append({'action': 'summary', 'text': summary})
    change = apply_changes(user_id, project_id, changes, author='tidy') if changes else None
    # What it left behind is tidy: nothing new to tidy until the next save.
    version = ProjectMemoryDocument.objects.filter(pk=doc.pk).values_list('version', flat=True).first()
    ProjectMemoryDocument.objects.filter(pk=doc.pk).update(tidied_version=version or 0)
    return change


# --- What the workspace shows --------------------------------------------------------

def serialize_change(change) -> Dict[str, Any]:
    source = change.source
    return {
        'id': change.id,
        'author': change.author,
        'source': (
            {
                'id': source.id,
                'kind': source.kind,
                'title': (source.goal or source.title or '').strip(),
            }
            if source is not None else None
        ),
        'lines': change.lines or [],
        'created_at': change.created_at.isoformat(),
        'undone': change.undone_at is not None,
    }


def serialize_entry(entry) -> Dict[str, Any]:
    return {
        'id': entry.id,
        'path': entry.path,
        'folder': entry.folder,
        'title': entry.title,
        'body': entry.body,
        'kept': entry.kept,
        'author': entry.author,
        'updated_at': entry.updated_at.isoformat(),
    }


def workspace_view(user, project_id) -> Dict[str, Any]:
    """The summary, the memories by folder, recent changes, and threads'
    notes not yet saved."""
    from ..models import ProjectMemoryChange

    doc = _document(user.id, project_id)
    entries = _ordered(_entries(user.id, project_id))
    changes = ProjectMemoryChange.objects.filter(
        user=user, project_id=project_id,
    ).select_related('source').order_by('-id')[:CHANGES_SHOWN]
    return {
        'summary': (doc.summary if doc is not None else '') or '',
        'summary_max_chars': SUMMARY_MAX_CHARS,
        'folders': [
            {
                'id': name,
                'label': label,
                'entries': [serialize_entry(e) for e in entries if e.folder == name],
            }
            for name, label in FOLDERS
        ],
        'version': doc.version if doc is not None else 0,
        'updated_at': doc.updated_at.isoformat() if doc is not None else None,
        'tidied_at': doc.tidied_at.isoformat() if doc is not None and doc.tidied_at else None,
        'changes': [serialize_change(c) for c in changes],
        'pending': pending_notes(user, project_id),
        # For the memory view from before memories had titles, which shows
        # and edits the memory as one document (save_document).
        'content': render_document(user.id, project_id),
        'sections': [label for _, label in FOLDERS],
        'max_chars': INDEX_MAX_CHARS,
    }
