"""
Pictures of people's apps, for the cards on the projects page.

A picture is the app's home page on a desktop screen, as a visitor who just
arrived sees it. The first is taken as soon as a new app's home page is up, and
another each time the app has changed (app_changed). While the owner is on
Imagi, their apps' missing or outdated ones are caught up (catch_up), so they
are ready before the projects page opens, which asks too (ensure_current).
app_version says which state of the app a picture shows.

Each picture uses a browser of its own with an empty profile, never the preview
browser an agent may be working in. The app's dev servers are reused when they
run. When they don't, they are started for the picture and stopped after it,
unless the owner opened the project meanwhile. One picture is taken at a time
in each process, and a file lock keeps two processes off the same project.
"""

import fcntl
import hashlib
import logging
import os
import shutil
import subprocess
import tempfile
import threading
import time
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import psutil
import requests
from django.conf import settings
from django.core.cache import cache
from django.db import close_old_connections
from django.utils import timezone

from . import sandbox
from .preview_service import PreviewService, browser_env, sidecar_stem

logger = logging.getLogger(__name__)

SCREEN = (1280, 800)
PICTURE_SCALE = 0.625  # 800 by 500, sharp on a card at twice its size
JPEG_QUALITY = 82
# How long a burst of changes must be quiet before a picture is taken.
SETTLE_S = 15
# A new app's first picture doesn't wait for quiet.
FIRST_SETTLE_S = 2
# How long the page may take to show something.
PAGE_TIMEOUT_S = 15
# A picture that failed is tried again after these waits, and then left until
# the app changes or GIVE_UP_S has passed.
RETRY_AFTER_S = (10, 30)
GIVE_UP_S = 1800
# How many of an owner's apps catch_up looks at: the ones edited last, which the
# projects page shows first, and then any with no picture at all.
CATCH_UP_RECENT = 6
CATCH_UP_MISSING = 12

# Has the page drawn anything? Vite's error overlay is not the app.
_DRAWN_JS = """(() => {
  if (document.querySelector('vite-error-overlay')) return 'error';
  if (document.readyState !== 'complete' || !document.body) return 'wait';
  const words = document.body.innerText.trim().length;
  return words > 20 || document.querySelector('img, svg, canvas') ? 'drawn' : 'wait';
})()"""


class PictureError(Exception):
    """The app could not be pictured."""


_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix='app-picture')
_lock = threading.Lock()
_queued = set()
_timers = {}


def enabled() -> bool:
    return getattr(settings, 'APP_PICTURES', True)


def head_commit(project_path: str) -> str:
    """The commit the project's working copy is on, or ''."""
    if not project_path or not os.path.isdir(os.path.join(project_path, '.git')):
        return ''
    try:
        result = subprocess.run(
            ['git', 'rev-parse', 'HEAD'], cwd=project_path,
            capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return ''
    return result.stdout.strip() if result.returncode == 0 else ''


def app_version(project_path: str) -> str:
    """What the app looks like now: its commit, and a digest of the frontend's
    changes not committed yet. A new app's home page is on screen before its
    first commit, and so are a working thread's edits."""
    head = head_commit(project_path)
    if not head:
        return ''
    try:
        diff = subprocess.run(
            ['git', '--no-optional-locks', 'diff', 'HEAD', '--', 'frontend'],
            cwd=project_path, capture_output=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return head
    if diff.returncode != 0 or not diff.stdout:
        return head
    return f'{head}+{hashlib.sha256(diff.stdout).hexdigest()[:16]}'


def app_changed(project_id) -> None:
    """The app's own files changed: date the project, and take a new picture
    once the changes stop coming."""
    from apps.Imagi.ProjectManager.models import Project, ProjectPicture

    if not project_id:
        return
    try:
        Project.objects.filter(pk=project_id).update(updated_at=timezone.now())
    except Exception:
        logger.warning('Could not date project %s', project_id, exc_info=True)
    if not enabled():
        return

    try:
        cache.delete(_failures_key(project_id))
        first = not ProjectPicture.objects.filter(project_id=project_id).exists()
    except Exception:
        first = False
    _queue_after(FIRST_SETTLE_S if first else SETTLE_S, project_id)


def _queue_after(seconds, project_id) -> None:
    """Queue a picture once this long has passed with no later call."""
    def due():
        with _lock:
            _timers.pop(project_id, None)
        _queue(project_id)

    with _lock:
        earlier = _timers.pop(project_id, None)
        if earlier is not None:
            earlier.cancel()
        timer = threading.Timer(seconds, due)
        timer.daemon = True
        _timers[project_id] = timer
        timer.start()


def ensure_current(project, version) -> bool:
    """Whether a newer picture than ``version`` is on its way, asking for one
    if the app has changed since (or there is none, version '')."""
    if not enabled():
        return False
    if project.generation_status in ('pending', 'generating'):
        # The home page isn't there yet. Its landing asks for the picture.
        return True
    current = app_version(project.project_path)
    if not current or current == version:
        return False
    failures = cache.get(_failures_key(project.pk), 0)
    if failures > len(RETRY_AFTER_S):
        return False
    with _lock:
        waiting = project.pk in _timers  # for a retry, or for its edits to pause
    if not failures and not waiting:
        _queue(project.pk)
    return True


def catch_up(user) -> None:
    """Ask for the pictures this owner's projects page would be missing."""
    from apps.Imagi.ProjectManager.models import Project

    if not enabled():
        return

    def run():
        close_old_connections()
        try:
            mine = Project.objects.filter(user=user, is_active=True).order_by('-updated_at')
            recent = list(mine.select_related('picture').defer('picture__image')[:CATCH_UP_RECENT])
            seen = [project.pk for project in recent]
            missing = list(mine.filter(picture=None).exclude(pk__in=seen)[:CATCH_UP_MISSING])
            for project in recent + missing:
                picture = getattr(project, 'picture', None)
                ensure_current(project, picture.version if picture else '')
        except Exception:
            logger.warning('Could not catch up on pictures for user %s', user.pk, exc_info=True)
        finally:
            close_old_connections()

    threading.Thread(target=run, name=f'app-pictures-{user.pk}', daemon=True).start()


def _failures_key(project_id) -> str:
    return f'app-picture-failures:{project_id}'


def _queue(project_id) -> None:
    with _lock:
        if project_id in _queued:
            return
        _queued.add(project_id)
    _worker.submit(_run, project_id)


def _run(project_id) -> None:
    from apps.Imagi.ProjectManager.models import Project

    with _lock:
        # Out of the queue as it starts, so a change made from here on
        # queues another.
        _queued.discard(project_id)
    close_old_connections()
    try:
        project = Project.objects.select_related('user').filter(pk=project_id, is_active=True).first()
        if project is not None:
            take_picture(project)
            cache.delete(_failures_key(project_id))
    except Exception as e:
        failures = cache.get(_failures_key(project_id), 0) + 1
        logger.warning('No picture of project %s (try %s): %s', project_id, failures, e)
        if failures <= len(RETRY_AFTER_S):
            wait = RETRY_AFTER_S[failures - 1]
            # Outlives the wait, and not by much in case this process ends first
            cache.set(_failures_key(project_id), failures, timeout=wait + 60)
            _queue_after(wait, project_id)
        else:
            cache.set(_failures_key(project_id), failures, timeout=GIVE_UP_S)
    finally:
        close_old_connections()


def take_picture(project) -> bool:
    """Picture the app as it is now. False when it already was, or when
    another process is at it."""
    from apps.Imagi.ProjectManager.models import Project, ProjectPicture

    lock_path = os.path.join(PreviewService(project).pid_dir, f'{sidecar_stem(project)}_picture.lock')
    with open(lock_path, 'w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
        version = app_version(project.project_path)
        if not version or ProjectPicture.objects.filter(project=project, version=version).exists():
            return False
        with _running_app(project) as app_url:
            image = shoot(app_url)
            # The project may have been deleted while its picture was taken.
            if not Project.objects.filter(pk=project.pk).exists():
                return False
            # Saved before its servers stop, which can take a while.
            ProjectPicture.objects.update_or_create(
                project=project, defaults={'image': image, 'version': version},
            )
    logger.info('Took a picture of project %s (%s KB)', project.pk, len(image) // 1024)
    return True


class _running_app:
    """The app's dev servers, for the length of one picture."""

    def __init__(self, project):
        from .browser_preview_service import BrowserPreviewService
        from . import live_preview_service as live

        self.project = project
        self.browser = BrowserPreviewService(project)
        self.live = live.enabled()
        self.preview = live.LivePreviewService(project) if self.live else self.browser
        self.started = False

    def __enter__(self) -> str:
        from .project_files_service import ensure_working_copy

        if not self.preview.is_running():
            if self.live and not _has_room():
                raise PictureError('no memory to spare for its servers')
            ensure_working_copy(self.project)
            self.started = True
            self.preview.start(prewarm=True)
        try:
            servers = PreviewService(self.project).ensure_preview()
            app_url = (servers.get('preview_url') or '').replace('localhost', '127.0.0.1').rstrip('/')
            if not app_url:
                raise PictureError('its servers gave no address')
            self.browser._wait_for_frontend(app_url)
        except Exception:
            self.__exit__()
            raise
        return app_url

    def __exit__(self, *_exc) -> None:
        if not self.started:
            return
        state = self.preview._load_state() or {}
        if state.get('prewarmed') and not self._kept_warm():
            try:
                self.preview.stop()
            except Exception:
                logger.warning('Could not stop project %s after its picture', self.project.pk, exc_info=True)

    def _kept_warm(self) -> bool:
        """One of the owner's recent projects, which run anyway while an Imagi
        tab is open (prewarm_recent)."""
        from apps.Imagi.ProjectManager.models import Project

        name = 'PREVIEW_LIVE_PREWARM_RECENT' if self.live else 'BROWSER_PREVIEW_PREWARM_RECENT'
        recent = Project.objects.filter(
            user_id=self.project.user_id, is_active=True, last_opened_at__isnull=False,
        ).order_by('-last_opened_at').values_list('pk', flat=True)[:getattr(settings, name, 3)]
        return self.project.pk in list(recent)


def _has_room() -> bool:
    """A picture never closes someone's preview to make room for itself."""
    from . import live_preview_service as live

    budget = getattr(settings, 'PREVIEW_MEMORY_BUDGET_MB', 2048)
    if not budget:
        return True
    used = sum(live.session_rss_mb(prefix) for prefix, _state in live._live_states())
    return used + live.DEFAULT_SESSION_MB <= budget


def shoot(app_url: str) -> bytes:
    """The page at ``app_url``'s root, as a JPEG."""
    from .browser_preview_service import find_chromium

    executable = find_chromium()
    if not executable:
        raise PictureError('there is no browser on this host')
    profile = tempfile.mkdtemp(prefix='imagi-picture-')
    sandbox.prepare_tree(profile)
    process = None
    log = open(os.path.join(profile, 'imagi.log'), 'w+')
    try:
        # The same flags, stripped environment and user as the preview
        # browser (BrowserPreviewService._launch_chromium says why).
        process = subprocess.Popen(
            [
                executable, '--headless', '--remote-debugging-port=0',
                '--remote-debugging-address=127.0.0.1', f'--user-data-dir={profile}',
                f'--window-size={SCREEN[0]},{SCREEN[1]}', '--hide-scrollbars',
                '--no-first-run', '--no-default-browser-check', '--disable-dev-shm-usage',
                '--disable-gpu', '--disable-background-networking', '--mute-audio',
                '--no-sandbox', 'about:blank',
            ],
            stdout=log, stderr=subprocess.STDOUT,
            env=browser_env(profile), **sandbox.child_privilege_kwargs(),
        )
        return _shoot_page(_devtools_port(process, profile), app_url + '/')
    finally:
        if process is not None:
            _end(process)
        log.close()
        shutil.rmtree(profile, ignore_errors=True)


def _devtools_port(process, profile) -> int:
    """The port Chromium picked, which it writes into its profile."""
    path = os.path.join(profile, 'DevToolsActivePort')
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            with open(os.path.join(profile, 'imagi.log'), errors='replace') as f:
                said = f.read()[-1500:].strip()
            raise PictureError(f'the browser closed as it started ({process.returncode}): {said}')
        try:
            with open(path) as f:
                return int(f.readline())
        except (OSError, ValueError):
            time.sleep(0.1)
    raise PictureError('the browser did not start in time')


def _shoot_page(port: int, url: str) -> bytes:
    from .browser_preview_service import CdpConnection
    from .preview_browser_tool import ANIMATION_SETTLE_JS

    # Opened straight on the app rather than navigated from the blank tab,
    # which some Chromium builds lose (see BrowserPreviewService._open_app_tab).
    tab = requests.put(
        f'http://127.0.0.1:{port}/json/new?{quote(url, safe=":/")}', timeout=10,
    ).json()
    conn = CdpConnection(tab['webSocketDebuggerUrl'], timeout=30)
    try:
        conn.call('Emulation.setDeviceMetricsOverride', {
            'width': SCREEN[0], 'height': SCREEN[1], 'deviceScaleFactor': 1, 'mobile': False,
        })

        def evaluate(expression):
            result = conn.call('Runtime.evaluate', {
                'expression': expression, 'returnByValue': True, 'awaitPromise': True,
            })
            return (result.get('result') or {}).get('value')

        deadline = time.monotonic() + PAGE_TIMEOUT_S
        while (seen := evaluate(_DRAWN_JS)) != 'drawn':
            if seen == 'error':
                raise PictureError('the app has an error')
            if time.monotonic() >= deadline:
                raise PictureError('its home page stayed empty')
            time.sleep(0.25)
        # Fonts, pictures and entrances, each with a limit.
        evaluate("""Promise.race([
          Promise.all([document.fonts.ready, ...[...document.images].filter(i => !i.complete)
            .map(i => new Promise(r => { i.onload = i.onerror = r }))]),
          new Promise(r => setTimeout(r, 4000)),
        ]).then(() => true)""")
        time.sleep(0.6)
        evaluate(ANIMATION_SETTLE_JS)
        if evaluate(_DRAWN_JS) != 'drawn':
            raise PictureError('the app has an error')
        shot = conn.call('Page.captureScreenshot', {
            'format': 'jpeg', 'quality': JPEG_QUALITY,
            'clip': {'x': 0, 'y': 0, 'width': SCREEN[0], 'height': SCREEN[1], 'scale': PICTURE_SCALE},
        })
    finally:
        conn.close()
    image = b64decode(shot.get('data') or '')
    if not image:
        raise PictureError('the picture came back empty')
    return image


def _end(process) -> None:
    try:
        parent = psutil.Process(process.pid)
        for child in parent.children(recursive=True):
            child.kill()
    except psutil.Error:
        pass
    process.kill()
    process.wait(timeout=10)
