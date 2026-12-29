"""
The project's dev servers, as the coordinator and threads see them.

The preview runs the app on two dev servers (Vite and Django's runserver)
that write what a developer would watch in a terminal to a log file each.
Nothing here streams or polls: the state is read from their pid files, ports
and the end of those logs, at the moments someone needs it.

- summary(): one line for the coordinator's prompt, read as its turn starts.
- report(): the server_logs tool, for the state plus the latest output.
- crash_errors(): why a server is down, for app_errors to report.
"""

import logging
import re
from typing import Dict, List

logger = logging.getLogger(__name__)

TAIL_BYTES = 16 * 1024
MAX_LINES = 120
_LABELS = {
    'ready': 'running',
    'reloading': 'restarting',
    'crashed': 'down after an error',
    'stopped': 'not running',
}
_ERROR_LINE = re.compile(r'error|exception', re.IGNORECASE)


def _service(project):
    from .live_preview_service import LivePreviewService
    return LivePreviewService(project)


def states(project) -> Dict[str, str]:
    """{'frontend': state, 'backend': state}, each ready, reloading, crashed
    or stopped."""
    service = _service(project)
    servers = service.server_states(service.servers._load_port_state() or {})
    return {name: servers[name]['state'] for name in ('frontend', 'backend')}


def summary(project) -> str:
    """The servers' state in one line for the coordinator's prompt."""
    now = states(project)
    if set(now.values()) == {'stopped'}:
        return "The app's dev servers aren't running; they start when the preview opens."
    line = "The app's dev servers right now: " + ', '.join(
        f'{name} {_LABELS[state]}' for name, state in now.items()
    ) + '.'
    if 'crashed' in now.values():
        line += ' server_logs shows why.'
    return line


def _tail(service, name, size=TAIL_BYTES) -> List[str]:
    from .live_preview_service import _strip_ansi

    path = service.servers.backend_log_file if name == 'backend' else service.servers.frontend_log_file
    return [line for line in _strip_ansi(service._tail(path, size)).splitlines() if line.strip()]


def report(project, server: str = 'both', lines: int = 40) -> Dict:
    """Each server's state and the last lines it wrote."""
    service = _service(project)
    lines = max(1, min(int(lines or 40), MAX_LINES))
    now = states(project)
    names = ('frontend', 'backend') if server not in now else (server,)
    return {
        name: {'state': _LABELS[now[name]], 'log': '\n'.join(_tail(service, name)[-lines:])}
        for name in names
    }


def crash_errors(project) -> List[str]:
    """For each server that is down after an error: the last lines it wrote
    about it, as one text. Empty when both are fine or simply not running."""
    service = _service(project)
    found = []
    for name, state in states(project).items():
        if state != 'crashed':
            continue
        tail = _tail(service, name, 4096)
        last = max((i for i, line in enumerate(tail) if _ERROR_LINE.search(line)), default=len(tail) - 1)
        found.append(f'[{name} server is down] ' + '\n'.join(tail[max(0, last - 3):last + 1]))
    return found
