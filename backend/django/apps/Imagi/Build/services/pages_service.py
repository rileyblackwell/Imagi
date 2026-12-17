"""
Derive the navigable pages of a generated project from its app routers.

The workspace preview shows an app/page menu. It used to guess route paths
from view-component filenames, which breaks as soon as a router maps a view
somewhere unconventional. This service reads each app's actual
``router/index.tsx`` (``router/index.ts`` in an older Vue project) from
the project's working copy instead, so the menu
always reflects the routes the running app really serves.

The router files are TypeScript, but the generated (and agent-edited) ones
are formulaic enough that a small brace-depth scanner recovers the route
tree without a real parser: ``path:`` entries nested more deeply than a
previous entry are children and get joined onto their parent's path, exactly
as React Router and vue-router both do.
"""

import logging
import os
import re

logger = logging.getLogger(__name__)

from . import frontend_stack

_TOKEN_RE = re.compile(
    r"(?P<open>\{)"
    r"|(?P<close>\})"
    r"|path:\s*(?P<pq>['\"])(?P<path>[^'\"]*)(?P=pq)"
    r"|component:\s*(?P<component>[^,\n}]+)"
    r"|element:\s*<(?P<element>\w+)"
)
_IMPORT_RE = re.compile(r"import\s+(\w+)\s+from\s+['\"]([^'\"]+)['\"]")


def list_app_pages(project):
    """Return [{name, title, pages: [{title, path}]}] for every app with routes."""
    project_path = project.project_path or ''
    apps_root = os.path.join(project_path, frontend_stack.apps_rel(project_path))
    if not os.path.isdir(apps_root):
        return []

    apps = []
    for app_name in sorted(os.listdir(apps_root)):
        router_file = next(
            (
                os.path.join(apps_root, app_name, 'router', name)
                for name in ('index.tsx', 'index.ts')
                if os.path.isfile(os.path.join(apps_root, app_name, 'router', name))
            ),
            None,
        )
        if router_file is None:
            continue
        try:
            with open(router_file, 'r', encoding='utf-8') as f:
                source = f.read()
            pages = _parse_router(source)
        except Exception as e:
            logger.warning(f"Could not parse router for app '{app_name}': {e}")
            continue
        if pages:
            apps.append({
                'name': app_name,
                'title': _humanize(app_name),
                'pages': pages,
            })
    return apps


def _parse_router(source):
    """Extract concrete leaf routes (path + display title) from router source."""
    imports = dict(_IMPORT_RE.findall(source))

    depth = 0
    stack = []   # [(depth, full_path)] of enclosing route entries
    entries = []  # [{'path': ..., 'component': None|str}] in document order

    for token in _TOKEN_RE.finditer(source):
        if token.group('open'):
            depth += 1
        elif token.group('close'):
            depth -= 1
        elif token.group('path') is not None:
            while stack and stack[-1][0] >= depth:
                stack.pop()
            parent = stack[-1][1] if stack else ''
            full = _join_paths(parent, token.group('path'))
            stack.append((depth, full))
            entries.append({'path': full, 'component': None})
        elif entries and entries[-1]['component'] is None and (
            token.group('component') or token.group('element')
        ):
            entries[-1]['component'] = (token.group('component') or token.group('element')).strip()

    pages = []
    seen = set()
    for entry in entries:
        path = entry['path']
        component = entry['component'] or ''
        # Only routes that render a view are navigable pages: this skips
        # layout-only parents (whose component lives outside views/) and
        # grouping entries with no component at all.
        source_ref = imports.get(component, component)
        if 'views/' not in source_ref.replace('\\', '/'):
            continue
        # Dynamic segments and catch-alls aren't directly addressable.
        if ':' in path or '*' in path:
            continue
        # Stripe checkout return pages only make sense mid-checkout; don't
        # offer them as navigable pages.
        if 'CheckoutReturn' in source_ref:
            continue
        if path in seen:
            continue
        seen.add(path)
        pages.append({'title': _page_title(path), 'path': path})
    return pages


def _join_paths(parent, child):
    """Join a nested route path onto its parent the way the routers do."""
    if child.startswith('/'):
        return child or '/'
    if not child:
        return parent or '/'
    return (parent.rstrip('/') or '') + '/' + child


# Concatenated route segments whose humanized form would read as one word
# ("signin" -> "Signin"). Map them to their natural multi-word titles.
_SEGMENT_ALIASES = {
    'signin': 'Sign in',
    'signup': 'Sign up',
    'signout': 'Sign out',
    # Short forms people know by their letters.
    'faq': 'FAQ',
    'faqs': 'FAQs',
}


def _page_title(path):
    """A page's plain name, in sentence case: '/book-a-table' -> 'Book a table'.

    The preview bar shows this name in place of the path, so it reads like
    everyday words. The frontend's pageNameFromPath mirrors it for pages no
    router lists.
    """
    segment = path.rstrip('/').rsplit('/', 1)[-1]
    if not segment:
        return 'Home'
    alias = _SEGMENT_ALIASES.get(segment.lower())
    if alias:
        return alias
    words = _humanize(segment).lower()
    return (words[:1].upper() + words[1:]) or 'Home'


def _humanize(value):
    spaced = re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', value)
    spaced = re.sub(r'[-_]+', ' ', spaced).strip()
    return ' '.join(word.capitalize() for word in spaced.split())
