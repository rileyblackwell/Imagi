"""
API views for the Build app.

Contains the builder workspace endpoints (files, directories, preview,
version control, app creation, layout) and the agent endpoints (the
Imagi agent plus conversation CRUD), merged from the former Builder
and Agents sub-apps.
"""

import json
import logging
import re
import traceback
from datetime import timedelta
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from asgiref.sync import sync_to_async
from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

from ..models import (
    AgentCheckIn,
    ProjectMemoryChange,
    ProjectMemoryEntry,
    AgentConversation,
    AgentMessage,
    CANONICAL_TREE_KINDS,
    TREE_WRITING_KINDS,
)
from ..services.base_agent import ImagiAgentService, DEFAULT_MODEL
from ..services.detached_runs import start_detached_run, watch_conversation
from ..services.thread_scheduler import start_waiting_threads
from ..services import model_defaults, project_memory, scheduling
from ..services.usage_limits import check_usage_allowed, record_usage
from ..services.create_file_service import CreateFileService
from ..services.view_file_service import ViewFileService
from ..services.delete_file_service import DeleteFileService
from ..services.models_service import (
    DEFAULT_REASONING_EFFORT,
    canonical_model_id,
    canonical_reasoning_effort,
    SERVICE_TIER_IDS,
    get_model_by_id,
)
from ..services.transcription_service import (
    TRANSCRIPTION_MODEL,
    InvalidAudio,
    TranscriptionFailed,
    TranscriptionUnavailable,
    transcribe_audio,
)
from ..services.safe_paths import resolve_safe
from ..services import live_preview_service as live_preview
from ..services.browser_preview_service import (
    BrowserNotRunning,
    BrowserPreviewError,
    BrowserPreviewService,
    evict_least_recent_previews,
    prewarm_recent_previews,
)
from apps.Imagi.ProjectManager.models import Project as PMProject
from rest_framework.exceptions import NotFound, APIException
from ..services.version_control_service import (
    MergeConflict,
    StaleForkPoint,
    VersionControlService,
)
from ..services.create_app_service import CreateAppService
from ..services import app_pictures, deploy_service

logger = logging.getLogger(__name__)

# Platform defaults for the builder (see IMAGI_BUILDER in imagi/settings.py);
# the fallbacks below keep tests and scripts working without it.
_BUILDER_SETTINGS = getattr(settings, 'IMAGI_BUILDER', {})

@method_decorator(never_cache, name='dispatch')
class ProjectDirectoriesView(APIView):
    """Return a flat list of project files for the builder workspace.

    This endpoint restores backward compatibility for the frontend, which first
    queries `/api/v1/builder/<project_id>/directories/` to render the workspace tree.
    It uses the Builder FileService to list files. For dual-stack projects, only
    frontend files are returned (frontend/react, or frontend/vuejs in older
    projects), including `src/apps`.
    """
    permission_classes = [IsAuthenticated]

    def get_project(self, project_id):
        try:
            return PMProject.objects.get(id=project_id, user=self.request.user, is_active=True)
        except PMProject.DoesNotExist:
            raise NotFound('Project not found')

    def get(self, request, project_id):
        try:
            project = self.get_project(project_id)

            # Materialize the working copy from the database if this
            # environment doesn't have the project files on disk yet.
            try:
                from ..services.project_files_service import ensure_working_copy
                ensure_working_copy(project)
            except Exception as hydrate_err:
                logger.warning(f"Could not ensure working copy before listing files: {hydrate_err}")

            view_file_service = ViewFileService(project=project)
            files = view_file_service.list_files()
            return Response(files)
        except APIException:
            raise
        except Exception:
            logger.exception("Error listing project files")
            raise

@method_decorator(never_cache, name='dispatch')
class FileContentView(APIView):
    """Get or update file content."""
    permission_classes = [IsAuthenticated]

    def get_project(self, project_id):
        """Get a project by ID, ensuring user has access."""
        try:
            return PMProject.objects.get(id=project_id, user=self.request.user, is_active=True)
        except PMProject.DoesNotExist:
            raise NotFound('Project not found')

    def get(self, request, project_id, file_path):
        try:
            # Get project from ProjectManager
            project = self.get_project(project_id)
            
            view_file_service = ViewFileService(project=project)
            content = view_file_service.get_file_content(file_path)
            return Response({'content': content})
        except APIException:
            raise
        except Exception:
            logger.exception("Error getting file content")
            raise
            
    def post(self, request, project_id, file_path):
        """Create or update file content."""
        try:
            # Get project from ProjectManager
            project = self.get_project(project_id)
            
            # Check if project path exists
            if not project.project_path:
                logger.error(f"Project path not found for project: {project.id}")
                return Response(
                    {'error': 'Project path not found. The project may not be properly initialized.'},
                    status=status.HTTP_404_NOT_FOUND
                )
                
            # Get content from request
            content = request.data.get('content', '')
            
            # Create parent directories if needed. file_path is the raw
            # <path:file_path> URL segment, so it is confined to the project
            # before anything is created on disk.
            import os
            dir_path = os.path.dirname(file_path)
            if dir_path:
                target_dir = resolve_safe(project.project_path, dir_path)
                try:
                    # Create all necessary parent directories
                    logger.info(f"Creating directory structure for {file_path}: {dir_path}")
                    os.makedirs(target_dir, exist_ok=True)
                except Exception as dir_error:
                    logger.error(f"Error creating directory structure: {str(dir_error)}")
                    # Continue anyway as the file creation might still succeed
            
            # Create or update the file
            view_file_service = ViewFileService(project=project)
            file_data = view_file_service.update_file(file_path, content)
            
            return Response(file_data, status=status.HTTP_201_CREATED)
        except APIException:
            raise
        except Exception:
            logger.exception("Error creating/updating file content")
            raise

@method_decorator(never_cache, name='dispatch')
class BrowserPreviewBaseView(APIView):
    """Shared plumbing for the browser-preview endpoints.

    The preview runs a real headless Chromium next to the project's dev
    servers on the backend host and tunnels frames/input through this API,
    so it behaves identically in development and production.
    """
    permission_classes = [IsAuthenticated]

    def get_project(self, project_id):
        """Get a project by ID, ensuring user has access."""
        try:
            return PMProject.objects.get(id=project_id, user=self.request.user, is_active=True)
        except PMProject.DoesNotExist:
            raise NotFound('Project not found')

    def get_service(self, project_id):
        return BrowserPreviewService(self.get_project(project_id))

    def handle_exception(self, exc):
        # Session died (browser killed, container restarted): 409 tells the
        # client to offer a restart rather than showing a hard failure.
        if isinstance(exc, BrowserNotRunning):
            return Response({'running': False, 'error': str(exc)},
                            status=status.HTTP_409_CONFLICT)
        if isinstance(exc, BrowserPreviewError):
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return super().handle_exception(exc)


class PreviewSessionView(BrowserPreviewBaseView):
    """Start / query / stop a project's browser preview session."""

    def get(self, request, project_id):
        if live_preview.enabled():
            service = live_preview.LivePreviewService(self.get_project(project_id))
            payload = service.status(touch=False)
            payload['mode'] = 'live'
            return Response(payload)
        service = self.get_service(project_id)
        if not service.is_running():
            return Response({'running': False})
        payload = service.frame()
        payload['running'] = True
        return Response(payload)

    def post(self, request, project_id):
        project = self.get_project(project_id)

        # Materialize the working copy from the database if this
        # environment doesn't have the project files on disk yet.
        try:
            from ..services.project_files_service import ensure_working_copy
            ensure_working_copy(project)
        except Exception as hydrate_err:
            logger.warning(f"Could not ensure working copy before preview: {hydrate_err}")

        # Ranks the project for the sign-in prewarm (prewarm_recent_previews).
        # update() rather than save(): opening a project isn't an edit, so
        # updated_at stays put.
        PMProject.objects.filter(pk=project.pk).update(last_opened_at=timezone.now())

        if live_preview.enabled():
            try:
                payload = live_preview.LivePreviewService(project).start()
                evict_least_recent_previews(request.user)
                return Response(payload)
            except Exception as e:
                logger.exception("Error starting live preview")
                return Response({
                    'running': False,
                    'mode': 'live',
                    'error': f'Preview failed to start: {str(e)}',
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        viewport = request.data.get('viewport') or {}
        try:
            service = BrowserPreviewService(project)
            payload = service.start(
                viewport=(viewport.get('width'), viewport.get('height')) if viewport else None,
                device_scale_factor=request.data.get('device_scale_factor'),
            )
            payload['running'] = True
            # Opening this project may push another of the owner's out of
            # their most recent few; that one's preview stops now.
            evict_least_recent_previews(request.user)
            return Response(payload)
        except Exception as e:
            logger.exception("Error starting browser preview")
            # The failure reason concerns the user's own project (npm install
            # output, missing scaffold, ...) and is what they need to fix it.
            return Response({
                'running': False,
                'error': f'Preview failed to start: {str(e)}'
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)

    def delete(self, request, project_id):
        try:
            if live_preview.enabled():
                result = live_preview.LivePreviewService(self.get_project(project_id)).stop()
                return Response(result)
            service = self.get_service(project_id)
            result = service.stop()
            return Response(result)
        except APIException:
            raise
        except Exception:
            logger.exception("Error stopping preview")
            raise


class PreviewPrewarmView(APIView):
    """Warm up previews for the signed-in owner's most recent projects.

    The client calls this at sign-in (or when it restores a session) and
    then on a heartbeat while Imagi is open, so the workspace opens onto a
    running preview whenever the owner gets there. Fire and forget: it
    answers at once and the boots run in the background. Repeat calls inside
    PREWARM_THROTTLE_SECONDS are no-ops.
    """
    permission_classes = [IsAuthenticated]
    PREWARM_THROTTLE_SECONDS = 60

    def post(self, request):
        from django.core.cache import cache

        key = f'preview-prewarm:{request.user.pk}'
        if not cache.add(key, True, timeout=self.PREWARM_THROTTLE_SECONDS):
            return Response({'started': False, 'reason': 'recently prewarmed'},
                            status=status.HTTP_202_ACCEPTED)
        app_pictures.catch_up(request.user)
        if live_preview.enabled():
            started = live_preview.prewarm_recent(request.user) is not None
            return Response({'started': started}, status=status.HTTP_202_ACCEPTED)
        # The size the owner's preview pane had last time, so a prewarmed
        # preview can go on screen without a resize. start() clamps both.
        viewport = request.data.get('viewport') or {}
        size = None
        if isinstance(viewport, dict):
            try:
                size = (int(viewport['width']), int(viewport['height']))
            except (KeyError, TypeError, ValueError):
                size = None
        try:
            dsf = float(request.data.get('device_scale_factor') or 0) or None
        except (TypeError, ValueError):
            dsf = None
        started = prewarm_recent_previews(
            request.user, viewport=size, device_scale_factor=dsf
        ) is not None
        return Response({'started': started}, status=status.HTTP_202_ACCEPTED)


class ProjectPagesView(BrowserPreviewBaseView):
    """List the project's navigable pages, read from its actual app routers.

    Powers the preview's app/page menu; parsing the generated router files
    keeps the menu truthful even when routes don't follow the default
    view-filename conventions.
    """

    def get(self, request, project_id):
        project = self.get_project(project_id)
        try:
            from ..services.project_files_service import ensure_working_copy
            ensure_working_copy(project)
        except Exception as hydrate_err:
            logger.warning(f"Could not ensure working copy before listing pages: {hydrate_err}")
        # Projects scaffolded before the home app owned about and contact
        # carry them as one-page apps of their own, which this menu would
        # show as a folder per page. Fold them back into home on the way
        # past — this is the request the menu is built from, so a project
        # regroups the first time its workspace opens. Never fatal.
        try:
            from ..services.site_apps_migration import regroup_site_apps
            regroup_site_apps(project)
        except Exception as regroup_err:
            logger.warning(f"Could not regroup site apps before listing pages: {regroup_err}")
        from ..services.pages_service import list_app_pages
        return Response({'apps': list_app_pages(project)})


# ---------------------------------------------------------------------------
# Hot preview endpoints (async)
# ---------------------------------------------------------------------------
# Under ASGI, every sync view in the process shares ONE thread, so a frame
# poll or scroll batch would queue behind whatever other sync view happens to
# be running (file saves, version control, ...). These four endpoints carry
# all of the preview's interactive traffic, so they are plain async views
# that push the blocking CDP work onto the thread pool instead. The installed
# DRF has no async APIView support, so they mirror agent_stream's pattern:
# manual token-only auth, and csrf_exempt is safe for the same reason it is
# there — only the Authorization header authenticates, and browsers never
# send it cross-origin. Success and preview-error response shapes are
# identical to the previous DRF views'.


def _preview_project(user, project_id):
    """The user's active project, or None.

    select_related('user') matters: BrowserPreviewService's constructor
    reads project.user.id, and the service runs on a non-thread-sensitive
    pool thread where lazy ORM access would open a per-thread DB connection
    that Django's request cleanup never closes.
    """
    return PMProject.objects.select_related('user').filter(
        id=project_id, user=user, is_active=True
    ).first()


def _preview_json_body(request):
    """The request body as a JSON object, or None if it is not one."""
    try:
        data = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


async def _run_preview_call(request, project_id, call, after=None, not_running_status=409):
    """Authenticate, resolve the project, then run ``call(service)``.

    ORM work (token auth, project fetch) stays on sync_to_async's default
    thread-sensitive executor — Django's managed sync thread and DB
    connection. The preview call runs with thread_sensitive=False: it only
    touches sockets, state files and psutil, never the ORM, and the CDP pool
    serializes each browser's connection behind its per-entry lock, so
    concurrent pool threads are safe.
    """
    user = await _authenticate_stream_request(request)
    if user is None:
        return JsonResponse({'error': 'Authentication required'}, status=401)

    project = await sync_to_async(_preview_project)(user, project_id)
    if project is None:
        return JsonResponse({'detail': 'Project not found'}, status=404)

    try:
        # The service is constructed inside the pool thread too: its
        # constructor touches the filesystem, which must not block the loop.
        payload = await sync_to_async(
            lambda: call(BrowserPreviewService(project)), thread_sensitive=False
        )()
    except BrowserNotRunning as e:
        # Session died (browser killed, container restarted): 409 tells the
        # client to offer a restart rather than showing a hard failure.
        return JsonResponse({'running': False, 'error': str(e)}, status=not_running_status)
    except BrowserPreviewError as e:
        return JsonResponse({'error': str(e)}, status=400)
    if after is not None:
        try:
            await after(user, project, payload)
        except Exception as e:  # pragma: no cover - never fail a frame over it
            logger.warning(f"Preview follow-up failed for project {project_id}: {e}")
    return JsonResponse(payload)


def _watch_app_errors(opened=False, showing=(), repeats=False):
    """The follow-up to a preview poll: the errors the app reported, each with
    where it stands (app_errors), for the workspace to show and ask about.

    ``opened`` marks the first poll of a workspace that was just opened;
    ``showing`` are the errors it has on screen, whose state it wants;
    ``repeats`` says the payload lists the page's errors on every poll.
    """
    from apps.Imagi.Build.services import app_errors

    async def follow_up(user, project, payload):
        errors = list(payload.get('console_errors') or [])
        errors += await sync_to_async(
            app_errors.new_server_log_errors, thread_sensitive=False
        )(project, opened)
        found = await app_errors.observe_and_start(
            user, project, errors, repeats=repeats,
        ) if errors else []
        rest = set(showing) - {error['id'] for error in found}
        if rest:
            found += await sync_to_async(app_errors.states)(user, project, rest)
        if found:
            payload['app_errors'] = found

    return follow_up


def _app_error_ids(value):
    """Ids of app errors from a request body, or none if it holds anything else."""
    if not isinstance(value, list):
        return []
    return [i for i in value[:50] if isinstance(i, int) and not isinstance(i, bool)]


@csrf_exempt
@never_cache
async def preview_frame(request, project_id):
    """Poll the latest screenshot; `etag` elides an unchanged frame.

    `probe=1` asks whether a session is already up: nothing running is then
    an answer (200, running false), not an error in the browser console.
    """
    if request.method != 'GET':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    etag = request.GET.get('etag')
    showing = [int(i) for i in request.GET.get('app_errors', '').split(',')[:50] if i.isdecimal()]
    return await _run_preview_call(
        request, project_id, lambda service: service.frame(etag=etag),
        after=_watch_app_errors(opened=not etag, showing=showing, repeats=True),
        not_running_status=200 if request.GET.get('probe') == '1' else 409,
    )


@csrf_exempt
@never_cache
async def preview_backdrop(request, project_id):
    """The page around the current scroll, for the client to scroll through."""
    if request.method != 'GET':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    cached_only = request.GET.get('cached') == '1'
    return await _run_preview_call(
        request, project_id, lambda service: service.backdrop(cached_only=cached_only)
    )


@csrf_exempt
@never_cache
async def preview_input(request, project_id):
    """Forward a batch of mouse/keyboard/wheel events to the page."""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    data = _preview_json_body(request)
    if data is None:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)
    return await _run_preview_call(
        request, project_id,
        lambda service: service.dispatch_input(
            data.get('events') or [], etag=data.get('etag'),
            frame=data.get('frame') is not False,
        ),
    )


@csrf_exempt
@never_cache
async def preview_navigate(request, project_id):
    """Navigate the page: goto (path within the app), back, forward, reload."""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    data = _preview_json_body(request)
    if data is None:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)
    return await _run_preview_call(
        request, project_id,
        lambda service: service.navigate(
            data.get('action') or 'goto', path=data.get('path')
        ),
    )


@csrf_exempt
@never_cache
async def preview_resize(request, project_id):
    """Match the browser viewport to the client's preview pane size."""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    data = _preview_json_body(request)
    if data is None:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)
    return await _run_preview_call(
        request, project_id,
        lambda service: service.resize(
            data.get('width'), data.get('height'),
            device_scale_factor=data.get('device_scale_factor'),
        ),
    )


# ---------------------------------------------------------------------------
# Live preview endpoints (PREVIEW_V2)
# ---------------------------------------------------------------------------


class PreviewConfigView(APIView):
    """Which preview the workspace should show: 'live' (the app in an
    iframe) or 'stream' (screenshots of a headless browser)."""
    permission_classes = [IsAuthenticated]

    @method_decorator(never_cache)
    def get(self, request):
        return Response({'mode': 'live' if live_preview.enabled() else 'stream'})


async def _run_live_call(request, project_id, call, after=None):
    """Like _run_preview_call, for the live preview's service."""
    if not live_preview.enabled():
        return JsonResponse({'error': 'The live preview is not enabled.'}, status=404)
    user = await _authenticate_stream_request(request)
    if user is None:
        return JsonResponse({'error': 'Authentication required'}, status=401)
    project = await sync_to_async(_preview_project)(user, project_id)
    if project is None:
        return JsonResponse({'detail': 'Project not found'}, status=404)
    try:
        payload = await sync_to_async(
            lambda: call(live_preview.LivePreviewService(project)), thread_sensitive=False
        )()
    except ValueError as e:
        return JsonResponse({'error': str(e)}, status=400)
    if after is not None:
        try:
            await after(user, project, payload)
        except Exception as e:  # pragma: no cover - never fail a status poll over it
            logger.warning(f"Live preview follow-up failed for project {project_id}: {e}")
    return JsonResponse(payload)


def _console_entries(data):
    entries = data.get('console_errors') if isinstance(data, dict) else None
    return entries if isinstance(entries, list) else []


@csrf_exempt
@never_cache
async def preview_status(request, project_id):
    """The status pill's poll, which doubles as the viewer heartbeat.

    The body carries console errors the page reported since the last poll;
    they are kept for the agent's live edits to read back, and answered in
    `app_errors`, along with new dev-server log errors: each waits for the
    user to press Fix it (preview_errors).
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    data = _preview_json_body(request)
    if data is None:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)
    entries = _console_entries(data)[:20]

    def call(service):
        payload = service.status(touch=data.get('visible') is not False)
        payload['console_errors'] = service.record_console(entries)
        return payload

    return await _run_live_call(
        request, project_id, call,
        after=_watch_app_errors(
            opened=data.get('opened') is True, showing=_app_error_ids(data.get('app_errors')),
        ),
    )


@csrf_exempt
@never_cache
async def preview_errors(request, project_id):
    """What the user decided about errors the app reported.

    {action: 'fix', ids} starts an agent on them, and is the only way one
    starts on an error nobody's work caused; {action: 'dismiss', ids} closes
    them for good. Serves both previews.
    """
    from apps.Imagi.Build.services import app_errors

    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    data = _preview_json_body(request)
    if data is None:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)
    user = await _authenticate_stream_request(request)
    if user is None:
        return JsonResponse({'error': 'Authentication required'}, status=401)
    project = await sync_to_async(_preview_project)(user, project_id)
    if project is None:
        return JsonResponse({'detail': 'Project not found'}, status=404)
    ids = _app_error_ids(data.get('ids'))
    action = data.get('action')
    if not ids or action not in ('fix', 'dismiss'):
        return JsonResponse({'error': 'Say which errors, and fix or dismiss.'}, status=400)
    if action == 'dismiss':
        await sync_to_async(app_errors.dismiss)(project, ids)
        return JsonResponse({'app_errors': []})
    try:
        return JsonResponse({'app_errors': await app_errors.fix_and_start(user, project, ids)})
    except app_errors.FixRefused as e:
        return JsonResponse(e.payload, status=e.status)


@csrf_exempt
@never_cache
async def preview_logs(request, project_id):
    """New Django and Vite log lines since the given byte offsets."""
    if request.method != 'GET':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    offsets = {}
    for name in ('backend', 'frontend'):
        raw = request.GET.get(name)
        if raw is not None:
            try:
                offsets[name] = max(0, int(raw))
            except ValueError:
                return JsonResponse({'error': f'Bad {name} offset'}, status=400)
    return await _run_live_call(request, project_id, lambda service: service.logs(offsets))


@csrf_exempt
@never_cache
async def preview_action(request, project_id):
    """Server actions: restart either server or both, migrate, reset the
    dev database."""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    data = _preview_json_body(request)
    if data is None:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)
    name = data.get('action')
    if name not in live_preview.LivePreviewService.ACTIONS:
        return JsonResponse({'error': 'Unknown action'}, status=400)
    return await _run_live_call(request, project_id, lambda service: service.action(name))

@method_decorator(never_cache, name='dispatch')
class CreateFileView(APIView):
    """Create a new file in a project."""
    permission_classes = [IsAuthenticated]

    def get_project(self, project_id):
        """Get a project by ID, ensuring user has access."""
        try:
            return PMProject.objects.get(id=project_id, user=self.request.user, is_active=True)
        except PMProject.DoesNotExist:
            raise NotFound('Project not found')

    def post(self, request, project_id):
        try:
            # Get project from ProjectManager
            project = self.get_project(project_id)
            
            # Check if project path exists
            if not project.project_path:
                logger.error(f"Project path not found for project: {project.id}")
                return Response(
                    {'error': 'Project path not found. The project may not be properly initialized.'},
                    status=status.HTTP_404_NOT_FOUND
                )
                
            # Copy request data before mutating: a form-encoded request
            # yields an immutable QueryDict, so assigning name/type below
            # would raise. .copy() returns a mutable copy for both JSON and
            # form payloads.
            file_data = request.data.copy()
            
            if not file_data.get('path') and not file_data.get('name'):
                return Response(
                    {'error': 'File path or name is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Create file using the CreateFileService
            create_file_service = CreateFileService(project=project)
            
            # Handle requests with path directly
            if file_data.get('path'):
                # Update file_data to include name field based on path if missing
                if not file_data.get('name'):
                    file_data['name'] = file_data['path']
                
                # Determine file type from extension if not provided
                if not file_data.get('type'):
                    import os
                    ext = os.path.splitext(file_data['path'])[1].lower()
                    if ext == '.html':
                        file_data['type'] = 'html'
                    elif ext == '.css':
                        file_data['type'] = 'css'
                    elif ext == '.js':
                        file_data['type'] = 'javascript'
                    elif ext == '.py':
                        file_data['type'] = 'python'
                    elif ext == '.json':
                        file_data['type'] = 'json'
                    elif ext == '.md':
                        file_data['type'] = 'markdown'
                    elif ext == '.vue':
                        file_data['type'] = 'vue'
                    elif ext in ('.ts', '.tsx'):
                        file_data['type'] = 'typescript'
                    else:
                        file_data['type'] = 'text'
            
            # Create the file (CreateFileService handles directory creation)
            result = create_file_service.create_file(file_data)
            
            # Automatic view/URL creation removed - implement via OpenAI Agents SDK if needed
            
            return Response(result, status=status.HTTP_201_CREATED)
        except APIException:
            raise
        except Exception:
            logger.exception("Error creating file")
            raise

@method_decorator(never_cache, name='dispatch')
class DeleteFileView(APIView):
    """Delete a file from a project."""
    permission_classes = [IsAuthenticated]

    def get_project(self, project_id):
        """Get a project by ID, ensuring user has access."""
        try:
            return PMProject.objects.get(id=project_id, user=self.request.user, is_active=True)
        except PMProject.DoesNotExist:
            raise NotFound('Project not found')

    def post(self, request, project_id, file_path):
        """Handle file deletion via POST method."""
        return self._delete_file(request, project_id, file_path)
        
    def delete(self, request, project_id, file_path):
        """Handle file deletion via DELETE method."""
        return self._delete_file(request, project_id, file_path)
        
    def _delete_file(self, request, project_id, file_path):
        """Common implementation for file deletion."""
        try:
            # Get project from ProjectManager
            project = self.get_project(project_id)
            
            # Check if project path exists
            if not project.project_path:
                logger.error(f"Project path not found for project: {project.id}")
                return Response(
                    {'error': 'Project path not found. The project may not be properly initialized.'},
                    status=status.HTTP_404_NOT_FOUND
                )
                
            # Delete file using the DeleteFileService
            delete_file_service = DeleteFileService(project=project)
            result = delete_file_service.delete_file(file_path)
            return Response(result, status=status.HTTP_200_OK)
        except APIException:
            raise
        except Exception:
            logger.exception("Error deleting file")
            raise


@method_decorator(never_cache, name='dispatch')
class VersionControlHistoryView(APIView):
    """Get version control history for a project."""
    permission_classes = [IsAuthenticated]

    def get_project(self, project_id):
        """Get a project by ID, ensuring user has access."""
        try:
            return PMProject.objects.get(id=project_id, user=self.request.user, is_active=True)
        except PMProject.DoesNotExist:
            raise NotFound('Project not found')

    def get(self, request, project_id):
        """Get commit history for the project."""
        try:
            # Get project
            project = self.get_project(project_id)
            
            # Use VersionControlService to get history
            version_service = VersionControlService(project=project)
            result = version_service.get_commit_history(request.user, project_id)
            
            if result.get('success'):
                return Response({
                    'success': True,
                    'versions': result.get('commits', [])
                })
            else:
                return Response({
                    'success': False,
                    'error': result.get('message', 'Failed to get version history')
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except APIException:
            raise
        except Exception:
            logger.exception("Error getting version history")
            raise
    
    def post(self, request, project_id):
        """Create a new version (commit)."""
        try:
            # Get project
            project = self.get_project(project_id)
            
            # Get request data
            file_path = request.data.get('file_path', None)
            description = request.data.get('description', None)
            
            # Use VersionControlService to create version
            version_service = VersionControlService(project=project)
            result = version_service.create_version_after_file_change(
                request.user, project_id, file_path, description
            )
            
            if result.get('success'):
                return Response({
                    'success': True,
                    'message': result.get('message', 'Successfully created version'),
                    'commit_hash': result.get('commit_hash')
                })
            else:
                return Response({
                    'success': False,
                    'error': result.get('message', 'Failed to create version')
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except APIException:
            raise
        except Exception:
            logger.exception("Error creating version")
            raise

@method_decorator(never_cache, name='dispatch')
class VersionControlResetView(APIView):
    """Reset project to a specific version."""
    permission_classes = [IsAuthenticated]

    def get_project(self, project_id):
        """Get a project by ID, ensuring user has access."""
        try:
            return PMProject.objects.get(id=project_id, user=self.request.user, is_active=True)
        except PMProject.DoesNotExist:
            raise NotFound('Project not found')

    def post(self, request, project_id):
        """Reset project to specified version."""
        try:
            # Get project
            project = self.get_project(project_id)
            
            # Get request data
            commit_hash = request.data.get('commit_hash', None)
            
            if not commit_hash:
                return Response({
                    'success': False,
                    'error': 'Commit hash is required'
                }, status=status.HTTP_400_BAD_REQUEST)
            # The hash is handed to `git rev-parse` and `git reset` as an
            # argument, so anything but a hex object name (an option such as
            # '--git-dir', a ref expression) is refused up front.
            if not re.fullmatch(r'[0-9a-fA-F]{4,40}', str(commit_hash)):
                return Response({
                    'success': False,
                    'error': 'Invalid commit hash'
                }, status=status.HTTP_400_BAD_REQUEST)

            # The reset runs `git reset --hard` on the canonical working
            # tree, so refuse while a canonical-tree (chat/lead) run is
            # live (same contract as the stream endpoint's agent_busy
            # guard). Task runs don't block it: their worktrees branched
            # from an earlier HEAD and keep their own checkouts, so a
            # canonical reset leaves them untouched.
            if _project_has_running_conversation(request.user, project_id):
                return Response({'detail': 'agent_busy'}, status=status.HTTP_409_CONFLICT)

            # Use VersionControlService to reset to version
            version_service = VersionControlService(project=project)
            result = version_service.reset_to_version(
                request.user, project_id, commit_hash
            )
            
            if result.get('success'):
                return Response({
                    'success': True,
                    'message': result.get('message', 'Successfully reset project to specified version')
                })
            else:
                return Response({
                    'success': False,
                    'error': result.get('message', 'Failed to reset project')
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except APIException:
            raise
        except Exception:
            logger.exception("Error resetting project")
            raise

@method_decorator(never_cache, name='dispatch')
class CreateAppView(APIView):
    """Create a new app (React, or Vue in older projects) with complete structure."""
    permission_classes = [IsAuthenticated]

    def get_project(self, project_id):
        """Get a project by ID, ensuring user has access."""
        try:
            return PMProject.objects.get(id=project_id, user=self.request.user, is_active=True)
        except PMProject.DoesNotExist:
            raise NotFound('Project not found')

    def post(self, request, project_id):
        """Create a new app from gallery or ensure default apps."""
        try:
            # Get project
            project = self.get_project(project_id)
            
            # Get request data
            action = request.data.get('action', 'create_app')  # 'create_app' or 'ensure_defaults'
            app_name = request.data.get('app_name', '')
            app_description = request.data.get('app_description', '')
            
            # Initialize service
            app_service = CreateAppService(user=self.request.user, project=project)
            
            if action == 'ensure_defaults':
                # Ensure default apps exist
                result = app_service.ensure_default_apps()
            else:
                # Create new app from gallery
                if not app_name:
                    return Response(
                        {'error': 'App name is required for app creation'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                result = app_service.create_app_from_gallery(
                    app_name=app_name,
                    app_description=app_description
                )
            
            if result.get('success'):
                return Response(result, status=status.HTTP_201_CREATED)
            else:
                return Response(result, status=status.HTTP_400_BAD_REQUEST)
                
        except APIException:
            raise
        except Exception:
            logger.exception("Error creating app")
            raise


# ---------------------------------------------------------------------------
# Agent endpoints (the Imagi agent, conversation CRUD)
# ---------------------------------------------------------------------------

def resolve_model(model):
    """
    Resolve a requested model id to a current model.

    Any offered model is accepted, a retired id (an older tab, a stored
    conversation) becomes its successor, and anything unrecognized falls back
    to the default model.
    """
    if model and get_model_by_id(model):
        return canonical_model_id(model)
    return DEFAULT_MODEL



def create_error_response(error, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR):
    """
    Create a properly rendered error response with CORS headers.
    """
    from rest_framework.renderers import JSONRenderer
    
    error_message = str(error)
    response = Response(
        {'error': error_message}, 
        status=status_code
    )
    
    response = add_cors_headers(response)
    
    if not hasattr(response, 'accepted_renderer') or not response.accepted_renderer:
        response.accepted_renderer = JSONRenderer()
    
    response.accepted_media_type = getattr(response, 'accepted_media_type', 'application/json')
    response.renderer_context = getattr(response, 'renderer_context', {})
    
    try:
        response.render()
    except Exception as e:
        logger.error(f"Error rendering response: {str(e)}")
        from django.http import HttpResponse
        return HttpResponse(
            content=json.dumps({'error': error_message}),
            content_type='application/json',
            status=status_code
        )
    
    return response


def add_cors_headers(response):
    """Add CORS headers to any response object."""
    response["Access-Control-Allow-Origin"] = "http://localhost:5174"
    response["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    response["Access-Control-Allow-Headers"] = "Authorization, Content-Type, Accept, X-Requested-With, x-csrftoken, x-api-client"
    response["Access-Control-Allow-Credentials"] = "true"
    response["Access-Control-Max-Age"] = "86400"
    return response


def _sse(event: dict) -> str:
    """Frame one event as an SSE message."""
    return f"data: {json.dumps(event)}\n\n"


async def _authenticate_stream_request(request):
    """Resolve the user for a streaming request from its auth token, or None.

    DRF's decorators are sync-only, so this endpoint authenticates by hand.
    Token only, deliberately: this view is csrf_exempt (DRF's CSRF handling
    comes with SessionAuthentication, which it cannot use), and honouring the
    session cookie without a CSRF check would let any origin drive an agent run
    against the victim's project. An Authorization header is not sent
    cross-origin by default, so requiring one closes that off. The frontend
    always authenticates by token.
    """
    from rest_framework.exceptions import AuthenticationFailed

    from apps.Auth.authentication import SignInTokenAuthentication

    if not request.META.get('HTTP_AUTHORIZATION'):
        return None
    try:
        result = await sync_to_async(SignInTokenAuthentication().authenticate)(request)
    except AuthenticationFailed:
        return None
    return result[0] if result else None


@csrf_exempt
async def agent_stream(request):
    """Stream an agent run as Server-Sent Events.

    Same work as the blocking `agent` endpoint, but the client sees text and
    tool activity as they happen instead of waiting for the whole run. The
    terminal "done" event carries the payload `agent` would have returned.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    user = await _authenticate_stream_request(request)
    if user is None:
        return JsonResponse({'error': 'Authentication required'}, status=401)

    try:
        payload = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)

    message = payload.get('message')
    project_id = payload.get('project_id')

    if not message:
        return JsonResponse({'error': 'Message is required'}, status=400)
    if not project_id:
        return JsonResponse({'error': 'Project ID is required'}, status=400)
    try:
        project_id = int(project_id)
    except (ValueError, TypeError):
        return JsonResponse({'error': 'Invalid project ID'}, status=400)

    conversation_id = payload.get('conversation_id')
    if conversation_id:
        try:
            conversation_id = int(conversation_id)
        except (ValueError, TypeError):
            conversation_id = None

    # The run is scoped to the caller: the project must be theirs, and a
    # conversation they name must be theirs and belong to that project. Without
    # this a caller could start a run that records another user's project id
    # on its context (later code looks the project up by that id alone).
    owns_project = await sync_to_async(
        PMProject.objects.filter(id=project_id, user=user, is_active=True).exists
    )()
    if not owns_project:
        return JsonResponse({'error': 'Project not found'}, status=404)
    if conversation_id:
        owns_conversation = await sync_to_async(
            AgentConversation.objects.filter(
                id=conversation_id, user=user, project_id=project_id
            ).exists
        )()
        if not owns_conversation:
            return JsonResponse({'error': 'Conversation not found'}, status=404)

    model = resolve_model(payload.get('model', DEFAULT_MODEL))
    reasoning_effort = payload.get('reasoning_effort')
    # Absent means "leave the conversation's tier as it is"; anything that
    # isn't a tier is Standard.
    service_tier = payload.get('service_tier')
    if service_tier is not None and service_tier not in SERVICE_TIER_IDS:
        service_tier = ''

    # Busy guard, scoped by what the run will edit. Chat/lead runs edit the
    # shared canonical tree, so only one of those may be live per project;
    # kind='task' runs edit their own git worktree, so a task is blocked only
    # while that same conversation is already running — tasks run in parallel
    # with the lead and with each other. Best-effort guard, not a lock: two
    # simultaneous submits may both pass, which is acceptable — this protects
    # against a user launching runs that trample each other's file edits, not
    # against a determined race.
    conversation = None
    if conversation_id:
        conversation = await sync_to_async(
            AgentConversation.objects.filter(id=conversation_id, user=user).first
        )()
    if conversation is not None and conversation.kind == 'task':
        if _conversation_is_running(conversation):
            return JsonResponse({'detail': 'agent_busy'}, status=409)
    else:
        busy = await sync_to_async(_project_has_running_conversation)(
            user, project_id, exclude_conversation_id=conversation_id
        )
        if busy:
            return JsonResponse({'detail': 'agent_busy'}, status=409)

    # Concurrency ceiling, checked with the allowance below: the allowance is
    # read before a run and written after it, so unbounded parallel runs would
    # each be admitted against the same pre-run total.
    #
    # Background subagents and the threads the user types in are counted
    # SEPARATELY, against their own ceilings. Sharing one budget meant the
    # subagents crowded the user out of their own main thread — three of them
    # working was the whole ceiling, so the next message to the main agent came
    # back 429 — and, worse, the lead's own in-flight run counted against the
    # tasks it was dispatching, so the third subagent of a three-way dispatch
    # was refused at birth. They are different resources and they get different
    # budgets: the main thread is never blocked by work it delegated.
    is_task_run = conversation is not None and conversation.kind == 'task'
    running = await sync_to_async(_user_running_run_count)(
        user,
        exclude_conversation_id=conversation_id,
        kinds=('task',) if is_task_run else CANONICAL_TREE_KINDS,
    )
    ceiling = (
        MAX_CONCURRENT_TASK_RUNS_PER_USER if is_task_run
        else MAX_CONCURRENT_CANONICAL_RUNS_PER_USER
    )
    if running >= ceiling:
        return JsonResponse(
            {
                'error': 'too_many_concurrent_runs',
                # Which budget was spent: the client re-queues a refused
                # subagent (its brief is still staged) but has to tell the
                # user about a refused message.
                'scope': 'task' if is_task_run else 'canonical',
                'detail': (
                    'You already have the maximum number of background agents '
                    'running. This one starts as soon as a slot frees up.'
                    if is_task_run else
                    'You already have the maximum number of agent runs in '
                    'progress. Wait for one to finish and try again.'
                ),
            },
            status=429,
        )

    # Plan usage limits: refuse before the stream opens, following the same
    # pre-stream JSON contract as the agent_busy 409 above.
    allowed, limit_payload = await sync_to_async(check_usage_allowed)(user)
    if not allowed:
        return JsonResponse(limit_payload, status=429)

    agent_service = ImagiAgentService(
        model=model, reasoning_effort=reasoning_effort, service_tier=service_tier
    )

    async def event_stream():
        # The run is started here, as the response begins, but it does not
        # belong to the response: if the connection drops it keeps going and
        # finishes on its own (see detached_runs). The response only relays
        # its events, plus keepalives while it is quiet.
        run = start_detached_run(
            lambda: agent_service.process_stream(
                user_input=message,
                user=user,
                model=model,
                project_id=project_id,
                current_file=payload.get('current_file'),
                conversation_id=conversation_id,
                reasoning_effort=reasoning_effort,
            ),
            user=user,
            conversation_id=conversation_id,
        )
        async for frame in run.frames(_sse):
            yield frame

    response = StreamingHttpResponse(
        event_stream(),
        content_type='text/event-stream',
    )
    response['Cache-Control'] = 'no-cache'
    # Tell nginx not to buffer this response; without it the whole stream is
    # held back and delivered at once, which defeats the point.
    response['X-Accel-Buffering'] = 'no'
    return response


def _sse_response(frames):
    response = StreamingHttpResponse(frames, content_type='text/event-stream')
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'
    return response


@csrf_exempt
async def conversation_events(request, conversation_id):
    """Watch a conversation's run live, as Server-Sent Events.

    Runs happen on the server; a browser only watches them. This is how it
    watches a thread the server started (a dispatch, a follow-up), and how
    any tab picks a run back up after its connection dropped: ?after=N
    resumes after event N. Without it, it follows the current run — or the
    next one, when work is waiting for the thread to start.
    """
    if request.method != 'GET':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    user = await _authenticate_stream_request(request)
    if user is None:
        return JsonResponse({'error': 'Authentication required'}, status=401)
    owned = await sync_to_async(
        AgentConversation.objects.filter(id=conversation_id, user=user).exists
    )()
    if not owned:
        return JsonResponse({'error': 'Not found'}, status=404)
    after = request.GET.get('after')
    try:
        after = int(after) if after not in (None, '') else None
    except ValueError:
        after = None
    return _sse_response(
        watch_conversation(conversation_id, user, _sse, after=after)
    )


@csrf_exempt
async def conversation_send(request, conversation_id):
    """Give a thread its next message, and start it on the server.

    The message is staged on the thread (exactly where the coordinator's
    message_task puts one) and the scheduler starts it now, or as soon as it
    is free — after its current run, or when a parallel slot opens. The
    browser then watches it with conversation_events. Sent with no message,
    it starts work that is already staged (retrying a thread whose run never
    began).
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    user = await _authenticate_stream_request(request)
    if user is None:
        return JsonResponse({'error': 'Authentication required'}, status=401)
    try:
        payload = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)
    message = str(payload.get('message') or '').strip()

    def stage():
        conversation = AgentConversation.objects.filter(
            id=conversation_id, user=user
        ).first()
        if conversation is None:
            return None, 'not_found'
        if conversation.kind != 'task':
            return None, 'not_a_thread'
        if conversation.archived_at is not None or conversation.review_status == 'dismissed':
            return None, 'discarded'
        fields = []
        queued = (conversation.queued_prompt or '').strip()
        # A retry re-sends what is already waiting; it must not queue twice.
        if message and not (queued == message or queued.endswith(f"\n\n{message}")):
            conversation.queued_prompt = f"{queued}\n\n{message}" if queued else message
            fields.append('queued_prompt')
        if not (conversation.queued_prompt or '').strip():
            return None, 'nothing_to_send'
        if conversation.review_status in ('failed', 'accepted'):
            # Asking it for more re-opens it; the run's start makes it
            # official, this makes the scheduler pick it up.
            conversation.review_status = 'active'
            fields.append('review_status')
        if fields:
            conversation.save(update_fields=fields)
        return conversation, None

    conversation, problem = await sync_to_async(stage)()
    if problem == 'not_found':
        return JsonResponse({'error': 'Not found'}, status=404)
    if problem:
        return JsonResponse({'error': problem}, status=400)
    outcome = await start_waiting_threads(user)
    conversation = await sync_to_async(
        AgentConversation.objects.get
    )(id=conversation_id)
    data = await sync_to_async(_serialize_conversation)(conversation)
    data['blocked'] = outcome.get('blocked')
    return JsonResponse(data, status=202)


# ---------------------------------------------------------------------------
# Conversation (agent instance) CRUD
# ---------------------------------------------------------------------------

# A run whose marker hasn't been refreshed within this window is treated as
# not running: a crashed worker never clears run_started_at. Long legitimate
# runs stay fresh via the streaming loop's heartbeat (base_agent.py), so this
# measures silence since the last event, not total run duration.
RUN_STALENESS_WINDOW = timedelta(minutes=10)

# Ceilings on one user's simultaneously-running agent runs, across every
# project. They exist to bound the usage-allowance overshoot described in
# _user_running_run_count, not to serialize work, so they are counted per
# resource rather than as one pooled total.
#
# Background subagents get the roomy one: running several at once is the point
# of dispatching them, and each is isolated in its own git worktree.
MAX_CONCURRENT_TASK_RUNS_PER_USER = _BUILDER_SETTINGS.get(
    'MAX_CONCURRENT_TASK_RUNS', 5
)
# Threads the user types in (lead/chat) get their own, so a busy set of
# subagents can never make the main thread unusable. The per-project busy guard
# already allows just one of these per project; this only bounds a user driving
# several projects at once.
MAX_CONCURRENT_CANONICAL_RUNS_PER_USER = _BUILDER_SETTINGS.get(
    'MAX_CONCURRENT_CANONICAL_RUNS', 3
)


def _conversation_is_running(conversation):
    started = conversation.run_started_at
    return bool(started and timezone.now() - started < RUN_STALENESS_WINDOW)


# How long a task may sit 'active' with its brief consumed and no run behind
# it before it is called dead. A task is legitimately in that shape for a
# moment between a turn-capped round ending and its continuation starting;
# a crashed worker leaves it there for good.
STRANDED_TASK_GRACE = timedelta(minutes=2)

# What the queue says about a task the sweep below had to give up on. The
# worker that ran it died without a word, so this is all anyone knows.
TASK_STRANDED_NOTE = (
    "This thread stopped responding before it finished, and nothing it "
    "started has been added to the app. Try it again to pick the job back up."
)

# What the queue says about a task the user stopped from the workspace.
TASK_STOPPED_NOTE = (
    "This thread was stopped before it finished. Nothing it started has "
    "been added to the app. Try it again to pick the job back up."
)


def _park_stranded_tasks(user, project_id):
    """Fail every task in this project whose run died without saying so.

    A run's own cleanup parks an interrupted task (base_agent._stream_once),
    so this is the backstop for the run that never got to clean up: a worker
    that crashed, a process that was killed, a row from before interrupted
    runs were parked at all. Such a task is 'active', its brief is consumed
    (so a run did start), and no run is behind it — the marker is stale or
    already cleared. Left alone it reads "starting" forever, on a card the
    user can do nothing with; parked as failed it reads as what it is, and
    offers a retry.

    Runs on the check-in poll and the conversation list, so a stranded task
    is noticed while the workspace is open without any tab having to own it.
    """
    now = timezone.now()
    stranded = AgentConversation.objects.filter(
        user=user,
        project_id=project_id,
        kind='task',
        review_status='active',
        queued_prompt='',
        archived_at__isnull=True,
        updated_at__lt=now - STRANDED_TASK_GRACE,
    ).filter(
        Q(run_started_at__isnull=True)
        | Q(run_started_at__lt=now - RUN_STALENESS_WINDOW)
    ).exclude(
        # Held on the coordinator's schedule (waiting for other work to land):
        # no run yet is exactly what it should have.
        tasks__status__in=scheduling.HELD_STATUSES,
    ).distinct()
    tasks = list(stranded)
    if not tasks:
        return
    service = ImagiAgentService()
    for task in tasks:
        logger.warning(
            "Task %s was left active with no run behind it; parking it as failed",
            task.id,
        )
        service._park_failed_task(task, TASK_STRANDED_NOTE)


def _project_has_running_conversation(
    user, project_id, exclude_conversation_id=None, kinds=CANONICAL_TREE_KINDS
):
    """Does any conversation of these kinds have a fresh run in this project?

    Backs the 409 agent_busy guards. Scoped to the canonical-tree kinds
    (chat/lead) by default: those runs edit the shared canonical tree and
    must be serialized, while kind='task' runs edit only their own git
    worktree — tasks neither block nor are blocked by this guard, so they
    run in parallel with the lead and with each other. The staleness window
    matches is_running, so a crashed worker that never cleared
    run_started_at cannot wedge the project.
    """
    threshold = timezone.now() - RUN_STALENESS_WINDOW
    qs = AgentConversation.objects.filter(
        user=user,
        project_id=project_id,
        run_started_at__gt=threshold,
        kind__in=kinds,
    )
    if exclude_conversation_id:
        qs = qs.exclude(id=exclude_conversation_id)
    return qs.exists()


def _user_running_run_count(user, exclude_conversation_id=None, kinds=None):
    """How many of this user's runs are in flight, across every project.

    The plan allowance is checked before a run and only debited after it, so
    concurrent runs all read the same pre-run total and all pass. Capping the
    number in flight bounds how far past the allowance that can carry: without
    it a user can start arbitrarily many runs on a single window's headroom.
    Uses the same fresh-run_started_at signal (and staleness window) as the
    agent_busy guards, so a crashed worker cannot wedge a user out.

    `kinds` narrows the count to one budget — background subagents, or the
    threads the user types in — so neither can crowd the other out.
    """
    threshold = timezone.now() - RUN_STALENESS_WINDOW
    qs = AgentConversation.objects.filter(user=user, run_started_at__gt=threshold)
    if kinds:
        qs = qs.filter(kind__in=kinds)
    if exclude_conversation_id:
        qs = qs.exclude(id=exclude_conversation_id)
    return qs.count()


def _conversation_total_tokens(conversation):
    """Sum input+output tokens across the conversation's message usage.

    None (not 0) when no message carries usage: absent usage means the run's
    tokens were never captured, never that it was free. Aggregated in Python
    because usage lives inside the metadata JSONField.
    """
    total = None
    metadatas = conversation.messages.exclude(metadata__isnull=True).values_list(
        'metadata', flat=True
    )
    for metadata in metadatas:
        usage = metadata.get('usage') if isinstance(metadata, dict) else None
        if not isinstance(usage, dict):
            continue
        input_tokens = usage.get('input_tokens')
        output_tokens = usage.get('output_tokens')
        if not isinstance(input_tokens, int) or not isinstance(output_tokens, int):
            continue
        total = (total or 0) + input_tokens + output_tokens
    return total


PREVIEW_LIMIT = 300
# A brief is a ticket written for the subagent, not a status line: it opens
# with the goal and then spends paragraphs on specifics. Only the opening is
# ever shown, and only when the lead wrote no user-facing goal to show
# instead, so this is deliberately tighter than a result summary.
BRIEF_LIMIT = 200
# A finished task's sign-off (or a blocked one's question) is shown WHOLE on
# the main thread's dispatch card — a summary whose last sentence is cut off
# fails at its one job of telling the user what happened. The instructions
# hold sign-offs to a short paragraph, so this cap is a runaway guard (matching
# the check-in body cap), not a display length.
SUMMARY_LIMIT = 2000


def _message_preview(text: str, limit: int = PREVIEW_LIMIT) -> str:
    """A message's gist on one line: markdown chrome off, lines run together.

    Not just the first line — a subagent's sign-off routinely opens with a
    heading ("Here's what I built:") and puts the substance underneath.
    Callers pick the limit for their surface: PREVIEW_LIMIT for list rows,
    SUMMARY_LIMIT where the text is meant to be read in full.
    """
    parts = []
    length = 0
    for raw in (text or '').splitlines():
        line = raw.strip()
        # Rules, fences and other pure-punctuation lines carry no content
        if not line or not line.strip('-=*_#`~ '):
            continue
        line = line.lstrip('#>* ').replace('**', '').replace('`', '')
        line = re.sub(r'^(?:[-*+]|\d+\.)\s+', '', line)
        if not line:
            continue
        parts.append(line)
        length += len(line) + 1
        if length >= limit:
            break
    return ' '.join(parts)[:limit]


def _conversation_brief(conversation) -> str:
    """What a task was asked to do, in the words the user should read.

    The lead writes that as `goal` at dispatch, and it is the whole point of
    the field, so it wins outright. Everything after it is a fallback for a
    task that has none — a dispatch from before goals existed, or a lead that
    skipped one: the brief, which says the right thing in an engineer's
    register. That lives in the task's opening user message, with
    queued_prompt covering the window before the run writes it.

    Non-task threads have nothing to report — their opening message is the
    user simply talking, which is not a description of any job.
    """
    if getattr(conversation, 'kind', 'chat') != 'task':
        return ''
    goal = (getattr(conversation, 'goal', '') or '').strip()
    if goal:
        return goal
    opening = conversation.messages.filter(role='user').order_by('created_at').first()
    source = opening.content if opening else (conversation.queued_prompt or '')
    return _message_preview(source, limit=BRIEF_LIMIT)


def _serialize_conversation(conversation):
    last_message = conversation.messages.order_by('-created_at').first()
    preview = _message_preview(last_message.content) if last_message else ''
    # The task's closing words — its summary of the changes, or the question
    # it stopped on. The dispatch card renders this in full, so it is a
    # separate, generously-capped field rather than the list-row preview.
    last_assistant = conversation.messages.filter(
        role='assistant'
    ).order_by('-created_at').first()
    summary = (
        _message_preview(last_assistant.content, limit=SUMMARY_LIMIT)
        if last_assistant else ''
    )
    return {
        'id': conversation.id,
        'title': conversation.title or '',
        'model_name': conversation.model_name,
        'reasoning_effort': conversation.reasoning_effort or DEFAULT_REASONING_EFFORT,
        'service_tier': conversation.service_tier or '',
        # The coordinator's thread defaults (workspace settings); every other
        # kind reports the platform default, which is what it would dispatch.
        'thread_model_name': resolve_model(conversation.thread_model_name),
        'thread_reasoning_effort': (
            conversation.thread_reasoning_effort or DEFAULT_REASONING_EFFORT
        ),
        'project_id': conversation.project_id,
        'kind': conversation.kind,
        'parent': conversation.parent_id,
        'review_status': conversation.review_status,
        'variant_group': conversation.variant_group,
        # The path itself is server-internal; the client only needs to know
        # whether this task has an unmerged worktree to review.
        'has_worktree': bool(conversation.worktree_path),
        'archived_at': conversation.archived_at.isoformat() if conversation.archived_at else None,
        'created_at': conversation.created_at.isoformat(),
        'updated_at': conversation.updated_at.isoformat(),
        'last_message_preview': preview,
        # What came back from the run, whole — the dispatch card's result.
        'last_assistant_summary': summary,
        # What this task was asked to do — the dispatch card reports it while
        # the run is live, where there is no result to show yet.
        'brief': _conversation_brief(conversation),
        # What this task is about to do, in the owner's words — the card's
        # body while the run is live; the sign-off above takes that spot once
        # the work lands.
        'overview': getattr(conversation, 'overview', '') or '',
        'is_running': _conversation_is_running(conversation),
        'total_tokens': _conversation_total_tokens(conversation),
        # A dispatched-but-not-yet-run task's brief: the client fires the run
        # with it (and _prepare_run clears it when that run starts).
        'queued_prompt': conversation.queued_prompt or '',
        # Where this thread stands on the coordinator's schedule: how its work
        # was placed and why, what it waits for, and what it was forked from.
        'schedule': (
            scheduling.thread_schedule(conversation)
            if conversation.kind == 'task' else None
        ),
    }


def _conversation_project(conversation):
    """The conversation's project row, or None (project_id is a plain int)."""
    if not conversation.project_id:
        return None
    return PMProject.objects.filter(
        id=conversation.project_id, user=conversation.user
    ).first()


def _take_back_live_edits(conversation):
    """A thread discarded before it merged: undo the edits it applied to the
    app live (live_apply), where the app still has its version. Best-effort."""
    if conversation.kind != 'task' or not conversation.worktree_path:
        return
    if conversation.review_status == 'accepted':
        return
    try:
        from apps.Imagi.Build.services import live_apply

        project = _conversation_project(conversation)
        if project and project.project_path:
            restored = live_apply.revert(
                conversation, project.project_path, conversation.worktree_path
            )
            if restored:
                logger.info(
                    f"Took {len(restored)} live edit(s) of discarded thread "
                    f"{conversation.id} back out of the app"
                )
    except Exception as e:
        logger.warning(
            f"Could not take back the live edits of conversation {conversation.id}: {e}"
        )


def _remove_conversation_worktree(conversation):
    """Best-effort removal of a task conversation's git worktree.

    Failures are logged, never raised: a leaked worktree directory must not
    block deleting or dismissing the conversation itself.
    """
    if not conversation.worktree_path:
        return
    try:
        project = _conversation_project(conversation)
        if project and project.project_path:
            VersionControlService().remove_task_worktree(
                project.project_path, conversation.id
            )
    except Exception as e:
        logger.warning(
            f"Could not remove worktree for conversation {conversation.id}: {e}"
        )


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def conversations_list_create(request):
    """List conversations for a project, or create a new one."""
    if request.method == 'GET':
        project_id = request.query_params.get('project_id')
        qs = AgentConversation.objects.filter(user=request.user)
        if project_id:
            try:
                project_id = int(project_id)
            except (ValueError, TypeError):
                return create_error_response('Invalid project_id', status.HTTP_400_BAD_REQUEST)
            # A workspace opening on a task whose run died while nobody was
            # looking should see it as failed, not as still starting.
            _park_stranded_tasks(request.user, project_id)
            qs = qs.filter(project_id=project_id)
        data = [_serialize_conversation(c) for c in qs.order_by('-updated_at')]
        return Response(data, status=status.HTTP_200_OK)

    # POST -> create
    try:
        project_id = request.data.get('project_id')
        model_name = request.data.get('model_name') or DEFAULT_MODEL
        title = (request.data.get('title') or '').strip()[:120]

        if project_id is not None:
            try:
                project_id = int(project_id)
            except (ValueError, TypeError):
                return create_error_response('Invalid project_id', status.HTTP_400_BAD_REQUEST)
            # Only the caller's own projects can hold their conversations.
            if not PMProject.objects.filter(id=project_id, user=request.user).exists():
                return create_error_response('Project not found', status.HTTP_404_NOT_FOUND)

        kind = request.data.get('kind')
        if kind not in ('lead', 'task'):
            kind = 'chat'
        variant_group = (request.data.get('variant_group') or '').strip()[:64]

        parent = None
        parent_id = request.data.get('parent')
        if parent_id is not None:
            try:
                parent = AgentConversation.objects.filter(
                    id=int(parent_id), user=request.user
                ).first()
            except (ValueError, TypeError):
                parent = None

        # Single-lead invariant: a project has at most one live lead thread.
        # Asking for another returns the existing one (200) instead of
        # creating a duplicate, so racing clients converge on the same lead.
        if kind == 'lead' and project_id is not None:
            existing_lead = AgentConversation.objects.filter(
                user=request.user,
                project_id=project_id,
                kind='lead',
                archived_at__isnull=True,
            ).order_by('created_at').first()
            if existing_lead is not None:
                return Response(
                    _serialize_conversation(existing_lead), status=status.HTTP_200_OK
                )

        # A new coordinator starts on the person's saved defaults (Settings >
        # Models), whatever the client asked for.
        coordinator_defaults = None
        if kind == 'lead':
            coordinator_defaults = model_defaults.defaults_for(request.user)['coordinator']
            model_name = coordinator_defaults['model']

        agent_service = ImagiAgentService(model=model_name)
        try:
            with transaction.atomic():
                conversation = agent_service.create_conversation(
                    user=request.user,
                    model=model_name,
                    project_id=project_id,
                    title=title,
                    kind=kind,
                    parent=parent,
                    variant_group=variant_group,
                )
                if coordinator_defaults is not None:
                    conversation.reasoning_effort = coordinator_defaults['effort']
                    conversation.service_tier = coordinator_defaults['service_tier']
                    conversation.save(update_fields=['reasoning_effort', 'service_tier'])
        except IntegrityError:
            # Lost the race against the one_live_lead_per_project constraint:
            # a concurrent request created the lead between our check and our
            # insert. Converge on the winner instead of erroring.
            existing_lead = AgentConversation.objects.filter(
                user=request.user,
                project_id=project_id,
                kind='lead',
                archived_at__isnull=True,
            ).order_by('created_at').first()
            if kind == 'lead' and existing_lead is not None:
                return Response(
                    _serialize_conversation(existing_lead), status=status.HTTP_200_OK
                )
            raise
        return Response(_serialize_conversation(conversation), status=status.HTTP_201_CREATED)
    except Exception as e:
        logger.error(f"Error creating conversation: {str(e)}")
        logger.error(traceback.format_exc())
        return create_error_response(str(e), status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticated])
def conversation_detail(request, conversation_id):
    """Retrieve, update, or delete a single conversation."""
    conversation = get_object_or_404(
        AgentConversation, id=conversation_id, user=request.user
    )

    if request.method == 'GET':
        return Response(_serialize_conversation(conversation), status=status.HTTP_200_OK)

    if request.method == 'DELETE':
        # A live task run is executing inside the worktree this delete would
        # remove: deleting under it leaves an orphan non-git directory (the
        # run's file tools recreate plain paths) and a run writing into a
        # dead tree. Same 409 contract as accept/dismiss. Canonical-tree
        # conversations have no worktree, so their delete-while-running flow
        # (disconnect the run, keep what landed) is unchanged.
        if conversation.kind == 'task' and _conversation_is_running(conversation):
            return Response({'detail': 'agent_busy'}, status=status.HTTP_409_CONFLICT)
        # A task's worktree would otherwise leak beside the project dir.
        _take_back_live_edits(conversation)
        _remove_conversation_worktree(conversation)
        conversation.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    # PATCH
    updated_fields = []
    if 'title' in request.data:
        conversation.title = (request.data.get('title') or '').strip()[:120]
        updated_fields.append('title')
    if 'model_name' in request.data:
        conversation.model_name = request.data.get('model_name') or conversation.model_name
        updated_fields.append('model_name')
    # Efforts off the ladder (an old tab's 'minimal') land on their nearest
    # rung; anything unrecognized is refused rather than stored.
    for field in ('reasoning_effort', 'thread_reasoning_effort'):
        if field in request.data:
            effort = canonical_reasoning_effort(request.data.get(field))
            if effort is None:
                return create_error_response(
                    f'Invalid {field}', status.HTTP_400_BAD_REQUEST
                )
            setattr(conversation, field, effort)
            updated_fields.append(field)
    if 'service_tier' in request.data:
        tier = request.data.get('service_tier') or ''
        if tier and tier not in SERVICE_TIER_IDS:
            return create_error_response('Invalid service_tier', status.HTTP_400_BAD_REQUEST)
        conversation.service_tier = tier
        updated_fields.append('service_tier')
    if 'thread_model_name' in request.data:
        requested = request.data.get('thread_model_name')
        if not (requested and get_model_by_id(requested)):
            return create_error_response(
                'Invalid thread_model_name', status.HTTP_400_BAD_REQUEST
            )
        conversation.thread_model_name = canonical_model_id(requested)
        updated_fields.append('thread_model_name')
    if 'archived' in request.data:
        archived = bool(request.data.get('archived'))
        # Unarchiving a lead while a newer live lead exists would violate the
        # single-lead invariant (and trip its DB constraint) — refuse rather
        # than resurrect a second live lead.
        if (
            not archived
            and conversation.kind == 'lead'
            and conversation.archived_at is not None
            and AgentConversation.objects.filter(
                user=request.user,
                project_id=conversation.project_id,
                kind='lead',
                archived_at__isnull=True,
            ).exclude(id=conversation.id).exists()
        ):
            return Response(
                {
                    'error': 'lead_exists',
                    'detail': 'This project already has a live lead thread.',
                },
                status=status.HTTP_409_CONFLICT,
            )
        conversation.archived_at = timezone.now() if archived else None
        updated_fields.append('archived_at')
        if archived and conversation.kind == 'task':
            scheduling.cancel_thread_tasks(conversation)

    if updated_fields:
        conversation.save(update_fields=updated_fields + ['updated_at'])

    return Response(_serialize_conversation(conversation), status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def conversation_cancel(request, conversation_id):
    """Release a conversation's running-run marker.

    The Stop button. A run is not tied to the connection that started it, so
    aborting the stream alone stops nothing: this sets cancel_requested_at,
    which the run's watcher (detached_runs) turns into a cancel in whichever
    server process the run lives. It also clears run_started_at at once, so
    is_running flips false and the project's agent_busy guard lifts without
    waiting for the run to wind down.
    """
    conversation = get_object_or_404(
        AgentConversation, id=conversation_id, user=request.user
    )
    # A subagent whose run is stopped is a subagent that will not finish, so
    # it fails, and says so — in the queue, with a retry. Left at 'active' it
    # read "starting" forever with no run behind it. Only a live task: a
    # finished one ('ready', 'input') has nothing running to stop, and a
    # cancel from a stale tab must not relabel it. The optional reason is the
    # client's account of why the run ended (the stream dropped, the request
    # never got through); the default is a plain stop.
    if conversation.kind == 'task' and conversation.review_status == 'active':
        reason = ''
        if isinstance(request.data, dict):
            reason = str(request.data.get('reason') or '').strip()[:500]
        ImagiAgentService()._park_failed_task(
            conversation, reason or TASK_STOPPED_NOTE
        )
    # Always flagged, even with no marker set: a task between two of its
    # continuation rounds has none for a moment, and the next round must
    # still see the Stop. Starting a run clears the flag.
    conversation.run_started_at = None
    conversation.cancel_requested_at = timezone.now()
    conversation.save(update_fields=['run_started_at', 'cancel_requested_at'])
    return Response(_serialize_conversation(conversation), status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def conversation_restore_checkpoint(request, conversation_id):
    """Rewind a conversation (and the project files) to a user message.

    Body: {"message_id": <id of a user message carrying a checkpoint>}

    Restores the working tree to the checkpoint commit captured when that
    message was sent, then deletes the message and everything after it —
    conversation and files rewind together, like Cursor's per-message
    restore. Returns the removed prompt text so the client can hand it back
    to the composer for editing.
    """
    conversation = get_object_or_404(
        AgentConversation, id=conversation_id, user=request.user
    )
    message = get_object_or_404(
        AgentMessage, id=request.data.get('message_id'), conversation=conversation
    )

    checkpoint = (message.metadata or {}).get('checkpoint')
    if message.role != 'user' or not checkpoint:
        return Response(
            {'error': 'That message has no restore point.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # A restore rewinds the tree the conversation's runs edit. For a task
    # that is its own worktree (checkpoints were committed there), guarded
    # only against that task's run; for chat/lead it is the canonical tree,
    # guarded against canonical-tree runs — task runs don't block it, their
    # worktrees branched from an earlier HEAD and are unaffected by a
    # canonical reset.
    if conversation.kind == 'task':
        if not conversation.worktree_path:
            return Response(
                {'error': 'This task no longer has a worktree to restore.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        if _conversation_is_running(conversation):
            return Response({'detail': 'agent_busy'}, status=status.HTTP_409_CONFLICT)
        result = VersionControlService().reset_to_version(
            request.user, conversation.project_id, checkpoint,
            tree_path=conversation.worktree_path,
        )
    else:
        if conversation.project_id and _project_has_running_conversation(
            request.user, conversation.project_id
        ):
            return Response({'detail': 'agent_busy'}, status=status.HTTP_409_CONFLICT)
        result = VersionControlService().reset_to_version(
            request.user, conversation.project_id, checkpoint
        )
    if not result.get('success'):
        return Response(
            {'error': result.get('message', 'Could not restore the project files.')},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Truncate the thread: the restored-to message and everything after it.
    # created_at can collide within a burst, so break ties by id.
    prompt_text = message.content
    conversation.messages.filter(created_at__gt=message.created_at).delete()
    conversation.messages.filter(created_at=message.created_at, id__gte=message.id).delete()
    # The rewind removed the reply that made a task reviewable.
    if conversation.kind == 'task' and conversation.review_status == 'ready':
        conversation.review_status = 'active'
        conversation.save(update_fields=['review_status', 'updated_at'])
    else:
        conversation.save(update_fields=['updated_at'])

    return Response({
        'success': True,
        'checkpoint': checkpoint,
        'prompt': prompt_text,
    }, status=status.HTTP_200_OK)


def _apply_task_worktree(conversation, project) -> dict:
    """Merge a finished task's worktree into the canonical tree.

    The single merge path shared by the manual accept endpoint and the
    auto-apply flow that runs when a solo task finishes: it commits and merges
    the task branch, re-syncs the ProjectFile mirror from the (now merged)
    canonical disk — worktree runs skip mirror writes by design — marks the
    task accepted, and removes the worktree.

    Returns {'ok': True} on success, or {'ok': False, 'error': <code>,
    'detail': <str>} when the merge conflicts, forks from a restored-away
    base, or otherwise fails — the canonical tree is left untouched in every
    failure case. Does NOT resolve check-ins; each caller owns its own queue
    bookkeeping (accept resolves the review card it acted on; auto-apply files
    a fresh "done" notification afterward).
    """
    service = VersionControlService()
    before = app_pictures.head_commit(project.project_path)
    try:
        result = service.merge_task_worktree(project.project_path, conversation.id)
    except MergeConflict as e:
        return {'ok': False, 'error': 'merge_conflict', 'detail': str(e)}
    except StaleForkPoint as e:
        # The canonical tree was restored to before this task's fork point;
        # merging would silently resurrect the restored-away history.
        return {'ok': False, 'error': 'stale_base', 'detail': str(e)}
    if not result.get('success'):
        return {
            'ok': False,
            'error': 'merge_failed',
            'detail': result.get('message', 'Could not merge the task worktree.'),
        }

    # The merge rewrote the canonical working copy wholesale — bring the
    # database mirror back in sync with disk.
    try:
        from ..services.project_files_service import import_project_from_disk
        import_project_from_disk(project)
    except Exception as sync_error:
        logger.error(f"Task merge succeeded but database re-sync failed: {sync_error}")
    # A thread that only answered a question leaves the app as it was.
    if app_pictures.head_commit(project.project_path) != before:
        app_pictures.app_changed(project.pk)

    service.remove_task_worktree(project.project_path, conversation.id)
    conversation.review_status = 'accepted'
    conversation.worktree_path = ''
    conversation.save(update_fields=['review_status', 'worktree_path', 'updated_at'])
    return {'ok': True}


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def conversation_accept(request, conversation_id):
    """Accept a reviewed task: merge its worktree into the canonical tree.

    Commits pending changes on both sides, merges the task branch, re-syncs
    the ProjectFile mirror from the (now merged) canonical disk — worktree
    runs skipped mirror writes by design — marks the task accepted, and
    removes the worktree. A conflicted merge is aborted and reported as a
    409 merge_conflict, leaving the canonical tree untouched.
    """
    conversation = get_object_or_404(
        AgentConversation, id=conversation_id, user=request.user
    )
    if conversation.kind != 'task' or not conversation.worktree_path:
        return Response(
            {'error': 'Only task conversations with a worktree can be accepted.'},
            status=status.HTTP_400_BAD_REQUEST
        )
    if _conversation_is_running(conversation):
        return Response({'detail': 'agent_busy'}, status=status.HTTP_409_CONFLICT)
    # The merge rewrites the canonical tree, so no run that WRITES that tree
    # may be live. Deliberately not the wider canonical-tree set: the lead
    # thread has no file tools, so merging while the user is mid-conversation
    # with it is safe — and refusing there would mean finished work sitting
    # unapplied for as long as the user keeps talking.
    if conversation.project_id and _project_has_running_conversation(
        request.user, conversation.project_id, kinds=TREE_WRITING_KINDS
    ):
        return Response({'detail': 'agent_busy'}, status=status.HTTP_409_CONFLICT)

    project = _conversation_project(conversation)
    if project is None or not project.project_path:
        return Response(
            {'error': 'Project not found for this conversation.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    outcome = _apply_task_worktree(conversation, project)
    if not outcome['ok']:
        if outcome['error'] in ('merge_conflict', 'stale_base'):
            return Response(
                {'error': outcome['error'], 'detail': outcome['detail']},
                status=status.HTTP_409_CONFLICT
            )
        return Response(
            {'error': outcome['detail']},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Accepting consumes the task's queue slot in the main thread.
    _resolve_conversation_check_ins(conversation)
    # The work landed: the schedule records it (work waiting on it is
    # released on the scheduler's next pass) and its memory notes are saved.
    scheduling.thread_landed(conversation)
    scheduling.release_waiting_tasks(request.user)
    project_memory.thread_landed(conversation)

    return Response({'status': 'accepted'}, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def conversation_dismiss(request, conversation_id):
    """Dismiss a task: discard its worktree without merging anything."""
    conversation = get_object_or_404(
        AgentConversation, id=conversation_id, user=request.user
    )
    if conversation.kind != 'task':
        return Response(
            {'error': 'Only task conversations can be dismissed.'},
            status=status.HTTP_400_BAD_REQUEST
        )
    # 'accepted' is terminal: the worktree is already merged into the
    # canonical tree, so relabeling it 'dismissed' (e.g. from a stale tab)
    # would make the record claim merged changes were discarded.
    if conversation.review_status == 'accepted':
        return Response(
            {
                'error': 'already_accepted',
                'detail': 'This task was already accepted; its changes are part of your app.',
            },
            status=status.HTTP_409_CONFLICT
        )
    if _conversation_is_running(conversation):
        return Response({'detail': 'agent_busy'}, status=status.HTTP_409_CONFLICT)

    _take_back_live_edits(conversation)
    _remove_conversation_worktree(conversation)
    conversation.review_status = 'dismissed'
    conversation.worktree_path = ''
    conversation.save(update_fields=['review_status', 'worktree_path', 'updated_at'])
    # Dismissing consumes the task's queue slot in the main thread.
    _resolve_conversation_check_ins(conversation)
    # Its work will never land: the schedule says so (work waiting on it is
    # held as blocked), and nothing it noted for memory survives.
    scheduling.cancel_thread_tasks(conversation)
    scheduling.release_waiting_tasks(request.user)
    project_memory.thread_discarded(conversation)

    return Response({'status': 'dismissed'}, status=status.HTTP_200_OK)


# ---------------------------------------------------------------------------
# Check-ins (the main thread's processing queue)
# ---------------------------------------------------------------------------

def _resolve_conversation_check_ins(conversation):
    """Mark every pending check-in for this task resolved (its queue slot is
    consumed by whatever action the caller just took)."""
    AgentCheckIn.objects.filter(
        conversation=conversation, status='pending'
    ).update(status='resolved', resolved_at=timezone.now())


def _serialize_check_in(check_in):
    task = check_in.conversation
    return {
        'id': check_in.id,
        'kind': check_in.kind,
        'body': check_in.body,
        # A question's one-tap choices and sketch, when it came with them.
        'options': list((check_in.details or {}).get('options') or []),
        'visual': (check_in.details or {}).get('visual') or '',
        'status': check_in.status,
        'created_at': check_in.created_at.isoformat(),
        'resolved_at': check_in.resolved_at.isoformat() if check_in.resolved_at else None,
        'project_id': check_in.project_id,
        'lead_id': check_in.lead_id,
        # Enough of the task's state to render and act on the queue card
        # without a second fetch.
        'task': {
            'id': task.id,
            'title': task.title or '',
            # The job in the user's own words, as the dispatch card in the
            # main thread names it — the card here is about the same subagent,
            # so it has to be recognisable as the same job.
            'goal': task.goal or '',
            'kind': task.kind,
            'review_status': task.review_status,
            'variant_group': task.variant_group,
            'has_worktree': bool(task.worktree_path),
            'is_running': _conversation_is_running(task),
        },
    }


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def check_ins_list(request):
    """The check-in queue for a project: first in, first out.

    Several subagents work at once, so several can come back within seconds of
    each other. They queue in the order they arrived and the user works through
    them one card at a time — no ranking, because the order things happened in
    is the one order the user can predict.

    Not every card asks for something. A 'done' entry says a subagent finished
    and its work is already in the app; it is there to be read and cleared. A
    'question' is the one thing a subagent genuinely needs back.

    Pending only by default — the queue the lead thread renders. Pass
    ?status=all for history.
    """
    project_id = request.query_params.get('project_id')
    if not project_id:
        return create_error_response('project_id is required', status.HTTP_400_BAD_REQUEST)
    try:
        project_id = int(project_id)
    except (ValueError, TypeError):
        return create_error_response('Invalid project_id', status.HTTP_400_BAD_REQUEST)

    # The poll is the one signal the workspace has that a background run
    # ended, so it is also where a run that ended without a word is noticed:
    # the sweep files the error check-in this same response then returns.
    _park_stranded_tasks(request.user, project_id)

    qs = AgentCheckIn.objects.filter(
        user=request.user, project_id=project_id
    ).select_related('conversation')
    status_param = request.query_params.get('status', 'pending')
    if status_param != 'all':
        qs = qs.filter(status=status_param)
    if status_param == 'pending':
        # A pick-one card for a take that has since been accepted (its sibling
        # merged, or the user accepted this one elsewhere) is a decision that
        # has already been made, so it is cleared on sight instead of shown.
        # Deliberately 'ready' only: a 'done' entry is accepted BY DEFINITION —
        # it exists because the work merged — and sweeping those would clear
        # every completion notice before the user ever saw it.
        applied = [
            ci.id for ci in qs
            if ci.kind == 'ready' and ci.conversation.review_status == 'accepted'
        ]
        if applied:
            AgentCheckIn.objects.filter(id__in=applied).update(
                status='resolved', resolved_at=timezone.now()
            )
            qs = qs.exclude(id__in=applied)
    # created_at can collide within a burst of simultaneous finishes; id
    # breaks the tie in arrival order so the queue is stable across polls.
    data = [_serialize_check_in(ci) for ci in qs.order_by('created_at', 'id')]
    return Response(data, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def check_in_resolve(request, check_in_id):
    """Resolve one check-in without further action (the queue's dismiss).

    Accepting/dismissing a task and re-running it resolve its check-ins as
    side effects; this endpoint is for clearing an entry the user has simply
    dealt with — read a completion notice, read an error, decided a question
    answer isn't needed.
    """
    check_in = get_object_or_404(AgentCheckIn, id=check_in_id, user=request.user)
    if check_in.status != 'resolved':
        check_in.status = 'resolved'
        check_in.resolved_at = timezone.now()
        check_in.save(update_fields=['status', 'resolved_at'])
    return Response(_serialize_check_in(check_in), status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def conversation_messages(request, conversation_id):
    """Return the transcript of a conversation, as the workspace renders it.

    Subagent reports are left out. They are stored in the lead conversation so
    the main agent remembers what work it handed off (base_agent._report_to_lead),
    but they are not part of the thread the user reads: a finished subagent is
    already reported on its own card in that thread, and repeating its sign-off
    as a second bubble is the same news told twice.

    ?after_id=<id> returns only what was added after that message.
    """
    conversation = get_object_or_404(
        AgentConversation, id=conversation_id, user=request.user
    )
    queryset = conversation.messages.order_by('created_at', 'id')
    after_id = request.query_params.get('after_id')
    if after_id:
        try:
            queryset = queryset.filter(id__gt=int(after_id))
        except (ValueError, TypeError):
            return create_error_response('Invalid after_id', status.HTTP_400_BAD_REQUEST)
    messages = [
        {
            'id': m.id,
            'role': m.role,
            'content': m.content,
            'timestamp': m.created_at.isoformat(),
            'metadata': m.metadata,
        }
        for m in queryset
        if not (isinstance(m.metadata, dict) and m.metadata.get('task_report'))
    ]
    return Response(messages, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def agent_transcribe(request):
    """Turn the composer's dictated clip into prompt text.

    The clip arrives as the multipart field `audio`; the reply is
    {'text': ...}, which the composer puts in the textbox for the user to
    read over and send. Nothing is sent to the agent from here.

    The same plan-usage gate as a run applies (429 with the usage payload),
    so an exhausted plan cannot keep spending on speech-to-text, and the
    clip's tokens are metered against the allowance the way a run's are.
    """
    upload = request.FILES.get('audio')
    if upload is None:
        return create_error_response('No audio was uploaded', status.HTTP_400_BAD_REQUEST)

    allowed, limit_payload = check_usage_allowed(request.user)
    if not allowed:
        return JsonResponse(limit_payload, status=429)

    try:
        text, usage = transcribe_audio(upload.read(), upload.content_type)
    except InvalidAudio as exc:
        return create_error_response(str(exc), status.HTTP_400_BAD_REQUEST)
    except TranscriptionUnavailable:
        logger.warning('Dictation requested but OPENAI_KEY is not configured')
        return create_error_response(
            'Dictation is not available on this server',
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    except TranscriptionFailed:
        logger.exception('Transcription failed for user %s', request.user.id)
        return create_error_response(
            "Couldn't transcribe that — try again",
            status.HTTP_502_BAD_GATEWAY,
        )

    try:
        record_usage(
            request.user,
            TRANSCRIPTION_MODEL,
            usage['input_tokens'],
            usage['output_tokens'],
            cost_usd=usage['cost_usd'],
        )
    except Exception:
        # Metering must never cost the user their transcript.
        logger.exception('Failed to record transcription usage')

    return Response({'text': text}, status=status.HTTP_200_OK)


# ---------------------------------------------------------------------------
# The coordinator's schedule and the project's shared memory
# ---------------------------------------------------------------------------

def _project_id_param(request):
    raw = request.query_params.get('project_id') or request.data.get('project_id')
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def project_schedule(request):
    """The coordinator's schedule for a project: every recent task, with its
    thread, placement, reason, dependencies, status and result."""
    project_id = _project_id_param(request)
    if project_id is None:
        return create_error_response('project_id is required', status.HTTP_400_BAD_REQUEST)
    return Response(
        {'tasks': scheduling.project_schedule(request.user, project_id)},
        status=status.HTTP_200_OK,
    )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def project_memory_view(request):
    """A project's shared memory: its summary, its memories by folder, recent
    changes and threads' notes not yet saved."""
    project_id = _project_id_param(request)
    if project_id is None:
        return create_error_response('project_id is required', status.HTTP_400_BAD_REQUEST)
    if not PMProject.objects.filter(id=project_id, user=request.user).exists():
        return create_error_response('Project not found', status.HTTP_404_NOT_FOUND)
    return Response(
        project_memory.workspace_view(request.user, project_id), status=status.HTTP_200_OK,
    )


def _memory_view_or_error(request, project_id, write):
    """Run a write to the memory and answer with the memory as it is now."""
    try:
        write()
    except LookupError as e:
        return create_error_response(str(e), status.HTTP_404_NOT_FOUND)
    except ValueError as e:
        return create_error_response(str(e), status.HTTP_400_BAD_REQUEST)
    return Response(
        project_memory.workspace_view(request.user, project_id), status=status.HTTP_200_OK,
    )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def project_memory_entries(request):
    """Add the user's own memory: a title and details in a folder. It is kept,
    so automatic saving never changes it."""
    project_id = _project_id_param(request)
    if project_id is None:
        return create_error_response('project_id is required', status.HTTP_400_BAD_REQUEST)
    if not PMProject.objects.filter(id=project_id, user=request.user).exists():
        return create_error_response('Project not found', status.HTTP_404_NOT_FOUND)
    return _memory_view_or_error(request, project_id, lambda: project_memory.add_entry(
        request.user, project_id, request.data.get('folder') or 'decisions',
        request.data.get('title') or '', request.data.get('body') or '',
    ))


@api_view(['PATCH', 'DELETE'])
@permission_classes([IsAuthenticated])
def project_memory_entry(request, entry_id):
    """Edit one memory (its title, details, folder, or whether it is kept),
    or remove it."""
    entry = get_object_or_404(ProjectMemoryEntry, id=entry_id, user=request.user)
    if request.method == 'DELETE':
        return _memory_view_or_error(
            request, entry.project_id, lambda: project_memory.delete_entry(request.user, entry.id),
        )
    fields = {
        name: request.data[name]
        for name in ('title', 'body', 'folder', 'kept')
        if name in request.data
    }
    return _memory_view_or_error(
        request, entry.project_id, lambda: project_memory.edit_entry(request.user, entry.id, fields),
    )


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def project_memory_summary(request):
    """Save the user's edit of the memory's summary."""
    project_id = _project_id_param(request)
    if project_id is None:
        return create_error_response('project_id is required', status.HTTP_400_BAD_REQUEST)
    if not PMProject.objects.filter(id=project_id, user=request.user).exists():
        return create_error_response('Project not found', status.HTTP_404_NOT_FOUND)
    return _memory_view_or_error(request, project_id, lambda: project_memory.save_summary(
        request.user, project_id, request.data.get('summary') or '',
    ))


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def project_memory_undo(request, change_id):
    """Undo one change to the memory: what it added goes, what it removed or
    changed comes back as it was."""
    change = get_object_or_404(ProjectMemoryChange, id=change_id, user=request.user)
    try:
        project_memory.undo_change(change)
    except ValueError as e:
        return create_error_response(str(e), status.HTTP_400_BAD_REQUEST)
    return Response(
        project_memory.workspace_view(request.user, change.project_id), status=status.HTTP_200_OK,
    )


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def project_deploy(request, project_id):
    """One-click deploy for a project the caller owns.

    GET says whether deploying is switched on, the site name it will use and
    where the last deploy stands. POST starts a deploy (an optional
    ``site_name`` picks the name); while deploying is off it answers 409 with
    a plain message and creates nothing.
    """
    project = get_object_or_404(PMProject, id=project_id, user=request.user, is_active=True)
    if request.method == 'GET':
        return Response(deploy_service.deploy_status(project), status=status.HTTP_200_OK)
    site_name = request.data.get('site_name')
    if site_name is not None and not isinstance(site_name, str):
        return create_error_response('site_name must be text', status.HTTP_400_BAD_REQUEST)
    try:
        deployment = deploy_service.start_deploy(project, request.user, site_name or None)
    except deploy_service.DeployNotAvailable as e:
        return Response({'error': str(e), 'available': False}, status=status.HTTP_409_CONFLICT)
    except ValueError as e:
        return create_error_response(str(e), status.HTTP_400_BAD_REQUEST)
    except deploy_service.DeployError as e:
        return Response(
            {'error': str(e), 'deployment': deploy_service.deploy_status(project)['deployment']},
            status=status.HTTP_502_BAD_GATEWAY,
        )
    return Response({'available': True, 'deployment': deployment}, status=status.HTTP_202_ACCEPTED)


@api_view(['GET', 'PUT'])
@permission_classes([IsAuthenticated])
def model_defaults_view(request):
    """The models the person's new coordinators and threads start on.

    GET returns both sides; PUT saves them ("Set new default"). Each side is
    {model, effort, service_tier}. Only coordinators and threads started
    after a save use it; nothing running is switched.
    """
    if request.method == 'PUT':
        try:
            saved = model_defaults.save_defaults(request.user, request.data)
        except model_defaults.InvalidDefaults as e:
            return create_error_response(str(e), status.HTTP_400_BAD_REQUEST)
        return Response(
            {**saved, 'saved': True}, status=status.HTTP_200_OK
        )
    return Response(
        {
            **model_defaults.defaults_for(request.user),
            'saved': model_defaults.has_saved_defaults(request.user),
        },
        status=status.HTTP_200_OK,
    )
