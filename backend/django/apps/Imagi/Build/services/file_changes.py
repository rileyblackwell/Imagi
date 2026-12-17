"""What a run changed in each file, kept so the owner can look if they want.

The workspace lists the parts of the app a reply changed by plain name ("Home
page", "Booking form"), with the code itself folded away behind "Show code".
That needs each file's before and after, and by the time anyone looks the
thread's copy of the project may already be merged and gone. So the run keeps
what each file held the first time it wrote to it (remember_baseline, called
by the write tools), and at the end compares that with what is on disk now
(summarize). The result rides on the reply's metadata as ``file_changes``.

Diffs are capped so a rewritten file never bloats the transcript: past the
cap the change is still listed, only the code is cut short.
"""
from __future__ import annotations

import difflib
import logging
import os
from typing import Any, Dict, List

logger = logging.getLogger(__name__)

# What a file must be under for its before-copy to be kept at all.
MAX_FILE_BYTES = 512 * 1024
# How much of one file's diff is kept.
MAX_DIFF_LINES = 400
MAX_DIFF_CHARS = 40_000
# How much diff one reply carries in all, past which later files list without code.
MAX_TOTAL_DIFF_CHARS = 200_000
# How many files one reply lists.
MAX_FILES = 60

# A before-copy that could not be kept (too big, not text).
UNREADABLE = object()


def _read(full_path: str):
    """The file's text, None if it is not there, UNREADABLE if not usable."""
    try:
        if not os.path.isfile(full_path):
            return None
        if os.path.getsize(full_path) > MAX_FILE_BYTES:
            return UNREADABLE
        with open(full_path, 'rb') as handle:
            raw = handle.read()
        if b'\0' in raw:
            return UNREADABLE
        return raw.decode('utf-8')
    except (OSError, UnicodeDecodeError):
        return UNREADABLE


def _root(context) -> str:
    return (
        getattr(context, 'effective_project_path', None)
        or getattr(context, 'project_path', None)
        or ''
    )


def remember_baseline(context, root: str, file_path: str) -> None:
    """Keep what file_path held before this run first wrote to it.

    Called by every write tool just before it writes. Only the first write
    counts, so the end-of-run comparison is against the file as the run found
    it. Never raises: this is a record, not part of the edit.
    """
    try:
        baselines = getattr(context, 'file_baselines', None)
        if baselines is None or not file_path or file_path in baselines:
            return
        if len(baselines) >= MAX_FILES:
            return
        real_root = os.path.realpath(root)
        full_path = os.path.realpath(os.path.join(root, file_path))
        if os.path.commonpath([real_root, full_path]) != real_root:
            return  # outside the project: the write tool refuses it anyway
        baselines[file_path] = _read(full_path)
    except Exception as e:  # pragma: no cover - never fail an edit
        logger.warning(f"Could not keep the before-copy of {file_path}: {e}")


def _diff(path: str, before: str, after: str) -> Dict[str, Any]:
    lines = list(difflib.unified_diff(
        before.splitlines(), after.splitlines(),
        fromfile=f'a/{path}', tofile=f'b/{path}', lineterm='', n=3,
    ))
    added = sum(1 for line in lines if line.startswith('+') and not line.startswith('+++'))
    removed = sum(1 for line in lines if line.startswith('-') and not line.startswith('---'))
    # The two header lines name the file, which the card already does.
    body = lines[2:]
    truncated = False
    if len(body) > MAX_DIFF_LINES:
        body = body[:MAX_DIFF_LINES]
        truncated = True
    text = '\n'.join(body)
    if len(text) > MAX_DIFF_CHARS:
        text = text[:MAX_DIFF_CHARS]
        truncated = True
    return {'added': added, 'removed': removed, 'diff': text, 'truncated': truncated}


def remember_new(context, file_path: str) -> None:
    """Note a file the run made some other way (a migration check_backend
    wrote): it was not there before."""
    baselines = getattr(context, 'file_baselines', None)
    if baselines is not None and file_path and len(baselines) < MAX_FILES:
        baselines.setdefault(file_path, None)


def summarize(context) -> List[Dict[str, Any]]:
    """Each file the run changed: path, how (added/updated/removed), line
    counts and the diff. Files written and then put back as they were are
    left out. Never raises."""
    try:
        baselines = getattr(context, 'file_baselines', None) or {}
        root = _root(context)
        if not baselines or not root:
            return []
        changes: List[Dict[str, Any]] = []
        budget = MAX_TOTAL_DIFF_CHARS
        real_root = os.path.realpath(root)
        for path, before in baselines.items():
            full_path = os.path.realpath(os.path.join(root, path))
            if os.path.commonpath([real_root, full_path]) != real_root:
                continue
            after = _read(full_path)
            if before is None and after is None:
                continue
            if before is None:
                change = 'added'
            elif after is None:
                change = 'removed'
            else:
                change = 'updated'
            entry: Dict[str, Any] = {'path': path, 'change': change}
            if before is UNREADABLE or after is UNREADABLE:
                entry.update({'added': 0, 'removed': 0, 'diff': '', 'truncated': True})
            else:
                if change == 'updated' and before == after:
                    continue
                entry.update(_diff(path, before or '', after or ''))
                if len(entry['diff']) > budget:
                    entry['diff'] = ''
                    entry['truncated'] = True
                budget -= len(entry['diff'])
            changes.append(entry)
        return changes
    except Exception as e:  # pragma: no cover - best effort
        logger.warning(f"Could not summarize this run's file changes: {e}")
        return []
