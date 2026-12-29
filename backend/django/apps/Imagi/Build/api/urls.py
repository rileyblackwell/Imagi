"""
URL patterns for the Build app API.

The Build app owns two public URL prefixes, kept from the former Builder
and Agents sub-apps so existing API paths stay stable:

    /api/v1/builder/...  - builder workspace endpoints
    /api/v1/agents/...   - agent chat / conversation endpoints
"""

from django.urls import include, path

from .views import (
    # Builder workspace views
    CreateFileView, DeleteFileView,
    FileContentView,
    PreviewConfigView,
    PreviewPrewarmView,
    PreviewSessionView,
    preview_action,
    preview_errors,
    preview_logs,
    preview_status,
    ProjectPagesView,
    preview_backdrop,
    preview_frame,
    preview_input,
    preview_navigate,
    preview_resize,
    VersionControlHistoryView, VersionControlResetView,
    CreateAppView,
    ProjectDirectoriesView,
    # Agent views
    agent_stream,
    agent_transcribe,
    conversations_list_create,
    conversation_detail,
    conversation_accept,
    conversation_cancel,
    conversation_events,
    conversation_send,
    conversation_dismiss,
    conversation_restore_checkpoint,
    conversation_messages,
    check_ins_list,
    check_in_resolve,
    project_schedule,
    project_memory_view,
    project_memory_undo,
    model_defaults_view,
    project_memory_entries,
    project_memory_entry,
    project_memory_summary,
    project_deploy,
)

builder_patterns = [
    # Builder workspace endpoints
    path('<int:project_id>/directories/', ProjectDirectoriesView.as_view(), name='api-project-directories'),
    # Browser preview: a headless Chromium on the backend renders the
    # project's dev servers; the client streams frames and sends input.
    path('<int:project_id>/preview/', PreviewSessionView.as_view(), name='api-preview'),
    # Sign-in hook: warm the owner's most recently opened previews.
    path('preview/prewarm/', PreviewPrewarmView.as_view(), name='api-preview-prewarm'),
    path('<int:project_id>/pages/', ProjectPagesView.as_view(), name='api-project-pages'),
    # The frame/input/navigate/resize endpoints are async views: preview
    # traffic runs on the thread pool instead of ASGI's single sync thread.
    path('<int:project_id>/preview/frame/', preview_frame, name='api-preview-frame'),
    path('<int:project_id>/preview/backdrop/', preview_backdrop, name='api-preview-backdrop'),
    path('<int:project_id>/preview/input/', preview_input, name='api-preview-input'),
    path('<int:project_id>/preview/navigate/', preview_navigate, name='api-preview-navigate'),
    path('<int:project_id>/preview/resize/', preview_resize, name='api-preview-resize'),
    # Live preview (PREVIEW_V2): the app itself in an iframe on the preview
    # origin; these carry its status, server logs and server actions.
    path('preview/config/', PreviewConfigView.as_view(), name='api-preview-config'),
    path('<int:project_id>/preview/status/', preview_status, name='api-preview-status'),
    path('<int:project_id>/preview/logs/', preview_logs, name='api-preview-logs'),
    path('<int:project_id>/preview/action/', preview_action, name='api-preview-action'),
    # Fix or dismiss the errors the app reported (either preview).
    path('<int:project_id>/preview/errors/', preview_errors, name='api-preview-errors'),

    # File management endpoints
    path('<int:project_id>/files/create/', CreateFileView.as_view(), name='api-create-file'),
    path('<int:project_id>/files/<path:file_path>/content/', FileContentView.as_view(), name='api-file-content'),
    path('<int:project_id>/files/<path:file_path>/delete/', DeleteFileView.as_view(), name='api-delete-file'),

    # Version control endpoints
    path('<int:project_id>/versions/', VersionControlHistoryView.as_view(), name='api-version-history'),
    path('<int:project_id>/versions/reset/', VersionControlResetView.as_view(), name='api-version-reset'),

    # App creation endpoint
    path('<int:project_id>/apps/create/', CreateAppView.as_view(), name='api-create-app'),

    # One-click deploy: put the app online and get its address back.
    path('<int:project_id>/deploy/', project_deploy, name='api-project-deploy'),
]

agents_patterns = [
    path('agent/stream/', agent_stream, name='agent_stream'),
    # Dictation: the composer's mic clip goes here and comes back as text.
    path('agent/transcribe/', agent_transcribe, name='agent_transcribe'),
    path('conversations/', conversations_list_create, name='conversations_list_create'),
    path('conversations/<int:conversation_id>/', conversation_detail, name='conversation_detail'),
    path('conversations/<int:conversation_id>/cancel/', conversation_cancel, name='conversation_cancel'),
    # Runs happen on the server: a thread is sent its next message here and
    # started there, and any tab watches a run live through events.
    path('conversations/<int:conversation_id>/send/', conversation_send, name='conversation_send'),
    path('conversations/<int:conversation_id>/events/', conversation_events, name='conversation_events'),
    # Task review: accept merges the task's worktree into the canonical
    # tree, dismiss discards it.
    path('conversations/<int:conversation_id>/accept/', conversation_accept, name='conversation_accept'),
    path('conversations/<int:conversation_id>/dismiss/', conversation_dismiss, name='conversation_dismiss'),
    path('conversations/<int:conversation_id>/restore/', conversation_restore_checkpoint, name='conversation_restore_checkpoint'),
    path('conversations/<int:conversation_id>/messages/', conversation_messages, name='conversation_messages'),
    # The main thread's processing queue: background tasks check in here
    # when they finish, need an answer, or fail.
    path('checkins/', check_ins_list, name='check_ins_list'),
    path('checkins/<int:check_in_id>/resolve/', check_in_resolve, name='check_in_resolve'),
    # The coordinator's schedule (the task graph) and the project's shared
    # memory, which every thread reads and the user can edit.
    path('schedule/', project_schedule, name='project_schedule'),
    path('memory/', project_memory_view, name='project_memory'),
    path('memory/entries/', project_memory_entries, name='project_memory_entries'),
    path('memory/entries/<int:entry_id>/', project_memory_entry, name='project_memory_entry'),
    path('memory/summary/', project_memory_summary, name='project_memory_summary'),
    path('memory/changes/<int:change_id>/undo/', project_memory_undo, name='project_memory_undo'),
    # The models new coordinators and threads start on (Settings > Models).
    path('model-defaults/', model_defaults_view, name='model_defaults'),
]

urlpatterns = [
    path('builder/', include(builder_patterns)),
    path('agents/', include(agents_patterns)),
]
