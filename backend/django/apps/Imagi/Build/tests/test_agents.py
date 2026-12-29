"""
Tests for the Agents app harness.

Covers the coding-agent tool implementations (read/edit/grep/glob, path
safety, plan tracking), conversation history compaction, and project memory
loading. The tools are tested through their plain implementation functions so
no OpenAI calls are made.
"""

import json
import os
import shutil
import tempfile
import time
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import PropertyMock, patch

from agents import MaxTurnsExceeded
from asgiref.sync import async_to_sync
from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.authtoken.models import Token

from apps.Imagi.Build.api.views import (
    MAX_CONCURRENT_TASK_RUNS_PER_USER,
    _project_has_running_conversation,
)
from apps.Imagi.Build.models import AgentCheckIn, AgentConversation, AgentMessage
from apps.Imagi.ProjectManager.models import Project as PMProject
from apps.Imagi.Build.services.base_agent import (
    CAPPED_NOTE_MAX_PAGES,
    LEAD_DISPATCH_FAILED_NOTE,
    LEAD_DISPATCH_RETRY_PROMPT,
    MAX_AGENT_TURNS,
    TASK_AUTO_CONTINUE_ROUNDS,
    TASK_MAX_TURNS,
    AgentContext,
    ImagiAgentService,
    RunBudgetExceeded,
    RunDeadlineExceeded,
    _capped_run_note,
    build_model_settings,
    compact_history,
    extract_run_metadata,
    lead_claims_unmade_dispatch,
    make_run_bounds_hook,
    usage_payload,
)
from apps.Imagi.Build.services.models_service import (
    canonical_model_id,
    compute_cost_usd,
    get_model_provider,
    get_backend_model_id,
    get_model_choices,
    get_model_display_name,
    resolve_reasoning_effort,
)
from apps.Imagi.Build.services.coding_agent import (
    INITIAL_BUILD_INSTRUCTIONS,
    INITIAL_BUILD_REASONING_EFFORT,
    INITIAL_BUILD_TIME_BUDGET_S,
    LEAD_AGENT_INSTRUCTIONS,
    PROJECT_MEMORY_MAX_CHARS,
    TASK_AGENT_INSTRUCTIONS,
    create_coding_agent,
    load_project_memory,
)
from apps.Imagi.Build.services.tools import (
    edit_file_impl,
    glob_impl,
    grep_impl,
    normalize_file_path,
    read_file_impl,
    resolve_safe_path,
    set_plan,
)
from apps.Payments.models import UsageEvent
from apps.Payments.services.plans import PLANS


async def _empty_stream():
    """A stream that opens and produces nothing.

    The endpoint's admission checks all run before the response is returned,
    so a test asking "was this run allowed to start?" only needs the run
    itself to be a no-op.
    """
    return
    yield  # pragma: no cover - makes this an async generator


class ToolTestBase(SimpleTestCase):
    """Create a throwaway dual-stack project tree on disk."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='agents_tools_')
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        # A minimal Project stand-in: the impls only use .project_path
        self.project = SimpleNamespace(project_path=self.root)

        self._write('frontend/vuejs/src/App.vue', '<template>\n  <div>App</div>\n</template>\n')
        self._write(
            'frontend/vuejs/src/apps/home/router/index.ts',
            "import { createRouter } from 'vue-router'\n\nconst routes = []\n\nexport default routes\n",
        )
        self._write('backend/django/manage.py', "#!/usr/bin/env python\nprint('manage')\n")

    def _write(self, rel_path, content):
        full = os.path.join(self.root, rel_path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, 'w', encoding='utf-8') as f:
            f.write(content)
        return full


class PathSafetyTests(ToolTestBase):
    def test_resolve_safe_path_allows_project_files(self):
        full = resolve_safe_path(self.project, 'frontend/vuejs/src/App.vue')
        self.assertTrue(full.startswith(os.path.realpath(self.root)))

    def test_resolve_safe_path_blocks_traversal(self):
        with self.assertRaises(ValueError):
            resolve_safe_path(self.project, '../outside.txt')
        with self.assertRaises(ValueError):
            resolve_safe_path(self.project, 'frontend/../../etc/passwd')

    def test_resolve_safe_path_blocks_git_metadata(self):
        for path in ('.git', '.git/config', 'frontend/../.git/hooks/pre-commit', '.GIT/config'):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    resolve_safe_path(self.project, path)
        # Only the .git segment is off limits, not names that contain it.
        resolve_safe_path(self.project, '.gitignore')
        resolve_safe_path(self.project, '.github/workflows/ci.yml')

    def test_normalize_adds_frontend_prefix_for_dual_stack(self):
        self.assertEqual(
            normalize_file_path(self.project, 'src/apps/home/views/About.vue'),
            'frontend/vuejs/src/apps/home/views/About.vue',
        )

    def test_normalize_adds_backend_prefix_for_python(self):
        self.assertEqual(
            normalize_file_path(self.project, 'apps/blog/models.py'),
            'backend/django/apps/blog/models.py',
        )

    def test_normalize_keeps_prefixed_paths(self):
        self.assertEqual(
            normalize_file_path(self.project, 'frontend/vuejs/src/App.vue'),
            'frontend/vuejs/src/App.vue',
        )


class ReadFileTests(ToolTestBase):
    def test_read_returns_line_numbered_output(self):
        out = read_file_impl(self.project, 'frontend/vuejs/src/App.vue')
        self.assertIn('[file: frontend/vuejs/src/App.vue | lines 1-3 of 3]', out)
        self.assertIn('1\t<template>', out)
        self.assertIn('3\t</template>', out)

    def test_read_supports_offset_and_limit(self):
        self._write('notes.md', '\n'.join(f'line {i}' for i in range(1, 11)))
        out = read_file_impl(self.project, 'notes.md', offset=4, limit=2)
        self.assertIn('lines 4-5 of 10', out)
        self.assertIn('4\tline 4', out)
        self.assertIn('5\tline 5', out)
        self.assertNotIn('6\tline 6', out)
        self.assertIn('more lines below', out)

    def test_read_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            read_file_impl(self.project, 'frontend/vuejs/src/Nope.vue')


class EditFileTests(TestCase):
    """Edit tests need the database: edit_file_impl writes through to the
    ProjectFile copy, so they run against a real Project row."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='agents_tools_')
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        self.user = User.objects.create_user(username='edituser', password='testpass123')

        from apps.Imagi.ProjectManager.models import Project as PMProject
        self.project = PMProject.objects.create(
            user=self.user, name="Edit Tools Project", project_path=self.root
        )

        self._write('frontend/vuejs/src/App.vue', '<template>\n  <div>App</div>\n</template>\n')
        self._write('backend/django/manage.py', "#!/usr/bin/env python\nprint('manage')\n")

    def _write(self, rel_path, content):
        full = os.path.join(self.root, rel_path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, 'w', encoding='utf-8') as f:
            f.write(content)
        return full

    def test_edit_replaces_unique_string(self):
        result = edit_file_impl(
            self.project,
            'frontend/vuejs/src/App.vue',
            '<div>App</div>',
            '<div>Updated</div>',
        )
        self.assertTrue(result['success'])
        self.assertEqual(result['replacements'], 1)
        with open(os.path.join(self.root, 'frontend/vuejs/src/App.vue')) as f:
            self.assertIn('<div>Updated</div>', f.read())

    def test_edit_rejects_missing_old_string(self):
        with self.assertRaises(ValueError) as cm:
            edit_file_impl(self.project, 'frontend/vuejs/src/App.vue', 'nonexistent', 'x')
        self.assertIn('not found', str(cm.exception))

    def test_edit_rejects_ambiguous_old_string(self):
        self._write('dup.txt', 'foo\nfoo\n')
        with self.assertRaises(ValueError) as cm:
            edit_file_impl(self.project, 'dup.txt', 'foo', 'bar')
        self.assertIn('2 times', str(cm.exception))

    def test_edit_replace_all(self):
        self._write('dup.txt', 'foo\nfoo\n')
        result = edit_file_impl(self.project, 'dup.txt', 'foo', 'bar', replace_all=True)
        self.assertEqual(result['replacements'], 2)
        with open(os.path.join(self.root, 'dup.txt')) as f:
            self.assertEqual(f.read(), 'bar\nbar\n')

    def test_edit_rejects_identical_strings(self):
        with self.assertRaises(ValueError):
            edit_file_impl(self.project, 'frontend/vuejs/src/App.vue', 'same', 'same')

    def test_edit_refuses_git_metadata(self):
        # .git/config can name a command (core.fsmonitor) that the backend's
        # own git calls would run, so the agent may never edit it.
        config = self._write('.git/config', '[core]\n\tbare = false\n')
        with self.assertRaises(ValueError):
            edit_file_impl(self.project, '.git/config', 'bare = false', 'fsmonitor = x')
        with open(config) as f:
            self.assertEqual(f.read(), '[core]\n\tbare = false\n')


class ToolWrapperTests(TransactionTestCase):
    """The @function_tool wrappers, invoked the way the Agents SDK invokes them.

    The *_impl functions have their own tests; these pin what the wrappers add
    on top: the JSON success/failure contract the model reads, the post-write
    disk checks, and the ProjectFile mirror.

    TransactionTestCase because the SDK runs sync tools on a worker thread,
    which cannot see rows held in a TestCase's open transaction.
    """

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='agents_wrappers_')
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        self.user = User.objects.create_user(username='wrapperuser', password='testpass123')

        from apps.Imagi.ProjectManager.models import Project as PMProject
        self.project = PMProject.objects.create(
            user=self.user, name='Wrapper Project', project_path=self.root
        )
        os.makedirs(os.path.join(self.root, 'frontend', 'vuejs', 'src'))
        os.makedirs(os.path.join(self.root, 'backend', 'django'))

    def _invoke(self, tool, ctx=None, **args):
        from agents.tool_context import ToolContext

        context = ctx or AgentContext(
            user_id=self.user.id, project_id=self.project.id, project_path=self.root
        )
        tool_ctx = ToolContext(
            context=context, tool_name=tool.name, tool_call_id='call_1',
            tool_arguments=json.dumps(args),
        )
        raw = async_to_sync(tool.on_invoke_tool)(tool_ctx, json.dumps(args))
        return json.loads(raw)

    def _mirror_paths(self):
        from apps.Imagi.Build.models import ProjectFile
        return set(
            ProjectFile.objects.filter(project=self.project).values_list('path', flat=True)
        )

    def test_create_then_delete_file_keeps_disk_and_mirror_in_step(self):
        from apps.Imagi.Build.services.tools import create_file, delete_file

        created = self._invoke(create_file, file_path='src/Hello.vue', content='<template/>')
        self.assertTrue(created['success'], created)
        self.assertEqual(created['path'], 'frontend/vuejs/src/Hello.vue')
        self.assertTrue(os.path.isfile(os.path.join(self.root, created['path'])))
        self.assertIn(created['path'], self._mirror_paths())

        deleted = self._invoke(delete_file, file_path=created['path'])
        self.assertTrue(deleted['success'], deleted)
        self.assertFalse(os.path.exists(os.path.join(self.root, created['path'])))
        self.assertNotIn(created['path'], self._mirror_paths())

    def test_failures_tell_the_model_the_operation_failed(self):
        from apps.Imagi.Build.services.tools import update_file

        result = self._invoke(update_file, file_path='../outside.txt', content='x')
        self.assertFalse(result['success'])
        self.assertIn('FAILED', result['instruction'])
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(self.root), 'outside.txt')))

    def test_delete_directory_refuses_the_project_root(self):
        from apps.Imagi.Build.services.tools import delete_directory

        for dir_path in ('', '.', '/'):
            with self.subTest(dir_path=dir_path):
                result = self._invoke(delete_directory, dir_path=dir_path)
                self.assertFalse(result['success'], result)
        self.assertTrue(os.path.isdir(os.path.join(self.root, 'frontend', 'vuejs', 'src')))

    def test_delete_directory_refuses_git_metadata(self):
        from apps.Imagi.Build.services.tools import delete_directory

        os.makedirs(os.path.join(self.root, '.git', 'objects'))
        result = self._invoke(delete_directory, dir_path='.git')
        self.assertFalse(result['success'], result)
        self.assertTrue(os.path.isdir(os.path.join(self.root, '.git', 'objects')))

    def test_worktree_runs_write_disk_but_not_the_mirror(self):
        # A task run edits its own worktree; mirroring those unmerged writes
        # under the canonical project would corrupt the mirror.
        from apps.Imagi.Build.services.tools import create_file

        worktree = tempfile.mkdtemp(prefix='agents_worktree_')
        self.addCleanup(lambda: shutil.rmtree(worktree, ignore_errors=True))
        ctx = AgentContext(
            user_id=self.user.id, project_id=self.project.id,
            project_path=self.root, effective_project_path=worktree,
        )
        result = self._invoke(create_file, ctx=ctx, file_path='notes.md', content='hi')
        self.assertTrue(result['success'], result)
        self.assertTrue(os.path.isfile(os.path.join(worktree, 'notes.md')))
        self.assertFalse(os.path.exists(os.path.join(self.root, 'notes.md')))
        self.assertNotIn('notes.md', self._mirror_paths())

    def test_another_users_project_is_unreachable(self):
        from apps.Imagi.Build.services.tools import read_file

        other = User.objects.create_user(username='wrapperother', password='testpass123')
        ctx = AgentContext(user_id=other.id, project_id=self.project.id)
        result = self._invoke(read_file, ctx=ctx, file_path='frontend/vuejs/src/App.vue')
        self.assertFalse(result['success'])
        self.assertIn('not found', result['error'])


class GrepGlobTests(ToolTestBase):
    def test_grep_finds_matches_with_line_numbers(self):
        result = grep_impl(self.project, r'createRouter')
        self.assertEqual(result['match_count'], 1)
        match = result['matches'][0]
        self.assertEqual(match['file'], os.path.join('frontend', 'vuejs', 'src', 'apps', 'home', 'router', 'index.ts'))
        self.assertEqual(match['line'], 1)
        self.assertIn('createRouter', match['text'])

    def test_grep_respects_include_filter(self):
        result = grep_impl(self.project, r'.', include='*.py')
        files = {m['file'] for m in result['matches']}
        self.assertTrue(all(f.endswith('.py') for f in files))

    def test_grep_scoped_to_subdirectory(self):
        result = grep_impl(self.project, r'print', path='backend')
        self.assertEqual(result['match_count'], 1)

    def test_grep_scoped_to_single_file(self):
        result = grep_impl(self.project, r'createRouter', path='frontend/vuejs/src/apps/home/router/index.ts')
        self.assertEqual(result['match_count'], 1)
        self.assertEqual(result['matches'][0]['file'], os.path.join('frontend', 'vuejs', 'src', 'apps', 'home', 'router', 'index.ts'))

    def test_grep_missing_path_raises(self):
        with self.assertRaisesRegex(ValueError, 'does not exist'):
            grep_impl(self.project, r'x', path='frontend/nope')

    def test_grep_skips_node_modules(self):
        self._write('frontend/vuejs/node_modules/pkg/index.js', 'createRouter\n')
        result = grep_impl(self.project, r'createRouter')
        self.assertEqual(result['match_count'], 1)

    def test_glob_recursive_pattern(self):
        result = glob_impl(self.project, 'frontend/**/*.vue')
        self.assertEqual(result['files'], ['frontend/vuejs/src/App.vue'])

    def test_glob_basename_pattern(self):
        result = glob_impl(self.project, '*.py')
        self.assertEqual(result['files'], ['backend/django/manage.py'])

    def test_glob_double_star_segment(self):
        result = glob_impl(self.project, '**/router/index.ts')
        self.assertEqual(result['files'], ['frontend/vuejs/src/apps/home/router/index.ts'])


class PlanTests(SimpleTestCase):
    def test_set_plan_stores_validated_steps(self):
        ctx = AgentContext(user_id=1)
        result = set_plan(ctx, [
            {'step': 'Find the router', 'status': 'completed'},
            {'step': 'Add the route', 'status': 'in_progress'},
            {'step': 'Create the view', 'status': 'pending'},
        ])
        self.assertEqual(result['steps'], 3)
        self.assertEqual(ctx.plan[1], {'step': 'Add the route', 'status': 'in_progress'})

    def test_set_plan_normalizes_bad_input(self):
        ctx = AgentContext(user_id=1)
        set_plan(ctx, [
            {'step': '  ', 'status': 'pending'},          # dropped: empty step
            {'step': 'Do work', 'status': 'bogus'},        # status coerced
        ])
        self.assertEqual(ctx.plan, [{'step': 'Do work', 'status': 'pending'}])

class CompactHistoryTests(SimpleTestCase):
    def test_short_history_unchanged(self):
        messages = [
            {'role': 'user', 'content': 'hello'},
            {'role': 'assistant', 'content': 'hi'},
        ]
        self.assertEqual(compact_history(messages, max_chars=1000), messages)

    def test_long_history_is_compacted(self):
        messages = [
            {'role': 'user', 'content': f'message number {i} ' + 'x' * 200}
            for i in range(20)
        ]
        compacted = compact_history(messages, max_chars=1000)
        self.assertLess(len(compacted), len(messages))
        # First message is the compaction summary
        self.assertIn('Conversation compacted', compacted[0]['content'])
        self.assertIn('message number 0', compacted[0]['content'])
        # Most recent message survives verbatim
        self.assertEqual(compacted[-1], messages[-1])

    def test_compaction_always_keeps_latest_message(self):
        messages = [
            {'role': 'user', 'content': 'a' * 5000},
            {'role': 'assistant', 'content': 'b' * 5000},
        ]
        compacted = compact_history(messages, max_chars=100)
        self.assertEqual(compacted[-1]['content'], 'b' * 5000)


class ExtractRunMetadataTests(SimpleTestCase):
    def test_extracts_tool_calls_and_changed_files(self):
        # Shapes mirror the Agents SDK RunItems: ToolCallItem exposes the tool
        # name on raw_item; ToolCallOutputItem exposes the tool's return value
        # as .output (type 'tool_call_output_item').
        items = [
            SimpleNamespace(type='tool_call_item', raw_item=SimpleNamespace(name='read_file')),
            SimpleNamespace(type='tool_call_output_item', output='[file: a.vue | lines 1-1 of 1]\n1\tx'),
            SimpleNamespace(type='tool_call_item', raw_item=SimpleNamespace(name='edit_file')),
            SimpleNamespace(
                type='tool_call_output_item',
                output='{"success": true, "path": "frontend/vuejs/src/App.vue", "replacements": 1}',
            ),
            SimpleNamespace(type='message_output_item'),
        ]
        metadata = extract_run_metadata(SimpleNamespace(new_items=items))
        self.assertEqual(metadata['tool_calls'], ['read_file', 'edit_file'])
        self.assertEqual(metadata['files_changed'], ['frontend/vuejs/src/App.vue'])

    def test_deduplicates_changed_files_and_ignores_failures(self):
        success = '{"success": true, "path": "a.py"}'
        failure = '{"success": false, "path": "b.py", "error": "nope"}'
        items = [
            SimpleNamespace(type='tool_call_output_item', output=success),
            SimpleNamespace(type='tool_call_output_item', output=success),
            SimpleNamespace(type='tool_call_output_item', output=failure),
        ]
        metadata = extract_run_metadata(SimpleNamespace(new_items=items))
        self.assertEqual(metadata['files_changed'], ['a.py'])

class _FakeStreamedRun:
    """Stands in for the SDK's RunResultStreaming."""

    def __init__(self, events, final_output='All done.', new_items=None):
        self._events = events
        self.final_output = final_output
        self.new_items = new_items or []

    async def stream_events(self):
        for event in self._events:
            yield event


def _delta_event(text):
    return SimpleNamespace(
        type='raw_response_event',
        data=SimpleNamespace(type='response.output_text.delta', delta=text),
    )


def _tool_call_event(name):
    return SimpleNamespace(
        type='run_item_stream_event',
        item=SimpleNamespace(type='tool_call_item', raw_item=SimpleNamespace(name=name)),
    )


class ProcessStreamTests(TestCase):
    """The streaming run: event order, persistence, and failure handling."""

    def setUp(self):
        self.user = User.objects.create_user(username='streamer', password='pw123456')
        self.service = ImagiAgentService()

        conversation = SimpleNamespace(id=7)
        self.context = AgentContext(user_id=self.user.id, project_id=1)
        self.persisted = []
        self.persisted_metadata = []

        def record_assistant_message(conv, content, metadata=None):
            self.persisted.append(content)
            self.persisted_metadata.append(metadata)

        self.service._prepare_run = lambda **kwargs: (
            conversation, self.context, [{'role': 'user', 'content': kwargs['user_input']}]
        )
        self.service.add_assistant_message = record_assistant_message

    async def _collect(self, **overrides):
        kwargs = {'user_input': 'build me a page', 'user': self.user, 'project_id': 1}
        kwargs.update(overrides)
        return [event async for event in self.service.process_stream(**kwargs)]

    def _run(self, fake_run, **overrides):
        with patch.object(type(self.service), 'agent', new_callable=PropertyMock) as mock_agent, \
                patch('apps.Imagi.Build.services.base_agent.Runner') as mock_runner:
            mock_agent.return_value = SimpleNamespace()
            mock_runner.run_streamed.return_value = fake_run
            return async_to_sync(self._collect)(**overrides)

    def test_streams_deltas_then_done(self):
        events = self._run(_FakeStreamedRun([_delta_event('Hel'), _delta_event('lo')]))

        self.assertEqual(events[0], {'type': 'start', 'conversation_id': 7})
        self.assertEqual(
            [e['text'] for e in events if e['type'] == 'delta'], ['Hel', 'lo']
        )
        done = events[-1]
        self.assertEqual(done['type'], 'done')
        self.assertTrue(done['success'])
        self.assertEqual(done['response'], 'All done.')
        self.assertEqual(done['conversation_id'], 7)
        # The reply is persisted exactly once, from the run's final output.
        self.assertEqual(self.persisted, ['All done.'])

    def test_reports_tool_calls_and_plan(self):
        self.context.plan = [{'step': 'write the page', 'status': 'done'}]
        events = self._run(_FakeStreamedRun([
            _tool_call_event('read_file'), _tool_call_event('update_plan'),
        ]))

        self.assertEqual(
            [e['name'] for e in events if e['type'] == 'tool_call'],
            ['read_file', 'update_plan'],
        )
        # A plan event follows update_plan so the UI can redraw it mid-run.
        plans = [e for e in events if e['type'] == 'plan']
        self.assertEqual(len(plans), 1)
        self.assertEqual(plans[0]['plan'], [{'step': 'write the page', 'status': 'done'}])

    def test_falls_back_to_streamed_text_when_final_output_missing(self):
        events = self._run(
            _FakeStreamedRun([_delta_event('partial ')], final_output=None)
        )
        self.assertEqual(events[-1]['response'], 'partial ')
        self.assertEqual(self.persisted, ['partial '])

    def test_requires_message_and_project(self):
        self.assertEqual(
            self._run(_FakeStreamedRun([]), user_input='')[0],
            {'type': 'error', 'error': 'Message is required'},
        )
        self.assertEqual(
            self._run(_FakeStreamedRun([]), project_id=None)[0],
            {'type': 'error', 'error': 'Project ID is required'},
        )

    def test_mid_run_failure_persists_partial_reply(self):
        # The agent may already have edited files before blowing up, so the
        # text it produced must not be silently dropped.
        class Exploding(_FakeStreamedRun):
            async def stream_events(self):
                yield _delta_event('I started ')
                raise RuntimeError('model exploded')

        events = self._run(Exploding([]))

        self.assertEqual(events[-1]['type'], 'error')
        self.assertIn('model exploded', events[-1]['error'])
        self.assertEqual(self.persisted, ['I started'])

    def test_done_event_reports_usage_and_persists_metadata(self):
        run = _FakeStreamedRun(
            [_tool_call_event('edit_file')],
            new_items=[
                SimpleNamespace(
                    type='tool_call_item',
                    raw_item=SimpleNamespace(
                        name='edit_file',
                        arguments='{"path": "frontend/vuejs/src/App.vue"}',
                    ),
                ),
                SimpleNamespace(
                    type='tool_call_output_item',
                    output='{"success": true, "path": "frontend/vuejs/src/App.vue"}',
                ),
            ],
        )
        run.context_wrapper = SimpleNamespace(
            usage=SimpleNamespace(input_tokens=1_000_000, output_tokens=100_000)
        )
        self.context.plan = [{'step': 'edit the page', 'status': 'completed'}]

        events = self._run(run)

        done = events[-1]
        self.assertEqual(done['type'], 'done')
        self.assertEqual(done['usage']['input_tokens'], 1_000_000)
        self.assertEqual(done['usage']['output_tokens'], 100_000)
        self.assertEqual(
            done['usage']['cost_usd'],
            compute_cost_usd(self.service.model, 1_000_000, 100_000),
        )

        metadata = self.persisted_metadata[0]
        self.assertEqual(
            metadata['tool_calls'],
            [{'name': 'edit_file', 'args': {'path': 'frontend/vuejs/src/App.vue'}}],
        )
        self.assertEqual(metadata['files_changed'], ['frontend/vuejs/src/App.vue'])
        self.assertEqual(metadata['plan'], [{'step': 'edit the page', 'status': 'completed'}])
        self.assertEqual(metadata['usage'], done['usage'])

        # The run's usage also feeds Payments' rolling-window metering.
        usage_event = UsageEvent.objects.get(user=self.user)
        self.assertEqual(usage_event.input_tokens, 1_000_000)
        self.assertEqual(usage_event.output_tokens, 100_000)
        self.assertEqual(usage_event.total_tokens, 1_100_000)
        self.assertEqual(usage_event.conversation_id, 7)
        # Metering is by cost, so the run's computed price — not its token
        # count — is what draws down the plan allowance.
        self.assertEqual(
            float(usage_event.cost_usd),
            compute_cost_usd(self.service.model, 1_000_000, 100_000),
        )

    def test_done_event_omits_usage_when_unavailable(self):
        # The fake run exposes no context_wrapper, mirroring an SDK result
        # without tracked usage: the field must be absent, not zeroed.
        events = self._run(_FakeStreamedRun([_delta_event('hi')]))

        self.assertNotIn('usage', events[-1])
        # A plain reply with no run artifacts persists NULL metadata.
        self.assertEqual(self.persisted_metadata, [None])
        # Unknown usage is never metered as zero tokens.
        self.assertFalse(UsageEvent.objects.exists())

    def test_max_turns_emits_error_code_and_persists_partial(self):
        class HitsTurnCap(_FakeStreamedRun):
            async def stream_events(self):
                yield _delta_event('Working on it ')
                raise MaxTurnsExceeded('Max turns (30) exceeded')

        events = self._run(HitsTurnCap([]))

        error = events[-1]
        self.assertEqual(error['type'], 'error')
        self.assertEqual(error['code'], 'max_turns')
        # Friendlier than the SDK's raw message, so it can be shown as-is.
        self.assertNotIn('Max turns (30) exceeded', error['error'])
        self.assertEqual(self.persisted, ['Working on it'])

    def test_interrupted_run_still_meters_usage(self):
        # A run cut off mid-stream has already spent tokens; skipping the
        # UsageEvent would make plan limits bypassable by stopping runs.
        class Exploding(_FakeStreamedRun):
            async def stream_events(self):
                yield _delta_event('I started ')
                raise RuntimeError('model exploded')

        run = Exploding([])
        run.context_wrapper = SimpleNamespace(
            usage=SimpleNamespace(input_tokens=5_000, output_tokens=250)
        )

        self._run(run)

        usage_event = UsageEvent.objects.get(user=self.user)
        self.assertEqual(usage_event.input_tokens, 5_000)
        self.assertEqual(usage_event.output_tokens, 250)
        self.assertEqual(usage_event.total_tokens, 5_250)
        self.assertEqual(usage_event.conversation_id, 7)
        # The persisted partial reply still omits usage from its metadata
        # (a mid-stream reading is a lower bound — display keeps "unknown").
        self.assertEqual(self.persisted, ['I started'])
        self.assertIsNone(self.persisted_metadata[0])

    def test_interrupted_run_without_usage_records_nothing(self):
        # No context_wrapper usage: absent means unknown — never a zero row.
        class Exploding(_FakeStreamedRun):
            async def stream_events(self):
                yield _delta_event('I started ')
                raise RuntimeError('model exploded')

        self._run(Exploding([]))

        self.assertFalse(UsageEvent.objects.exists())


class AgentStreamEndpointTests(TestCase):
    """Auth on the SSE endpoint, which cannot use DRF's sync-only decorators."""

    def setUp(self):
        self.user = User.objects.create_user(username='api', password='pw123456')
        self.url = reverse('agent_stream')
        # agent_stream only runs on a project the caller owns.
        self.project = PMProject.objects.create(id=1, user=self.user, name='Mine')

    def test_rejects_unauthenticated_request(self):
        resp = self.client.post(
            self.url, data='{"message": "hi", "project_id": 1}',
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 401)

    def test_rejects_session_auth_without_token(self):
        # csrf_exempt + cookie auth would let any origin drive an agent run,
        # so a session alone must not authenticate this endpoint.
        self.client.force_login(self.user)
        resp = self.client.post(
            self.url, data='{"message": "hi", "project_id": 1}',
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 401)

    def test_validates_body(self):
        token = Token.objects.create(user=self.user)
        resp = self.client.post(
            self.url, data='{"project_id": 1}', content_type='application/json',
            HTTP_AUTHORIZATION=f'Token {token.key}',
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn('Message is required', resp.json()['error'])

    def test_rejects_run_when_over_usage_limit(self):
        # Free-plan weekly window exhausted -> refused before the stream opens,
        # with the same pre-stream JSON contract as agent_busy. The user has no
        # Subscription row, so their plan is the default 'free' tier.
        UsageEvent.objects.create(
            user=self.user, model_name='gpt-5.6-terra',
            input_tokens=1_000_000, output_tokens=0, total_tokens=1_000_000,
            cost_usd=PLANS['free']['weekly_usd'],
        )
        token = Token.objects.create(user=self.user)
        resp = self.client.post(
            self.url, data='{"message": "hi", "project_id": 1}',
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Token {token.key}',
        )
        self.assertEqual(resp.status_code, 429)
        body = resp.json()
        self.assertEqual(body['error'], 'usage_limit_exceeded')
        self.assertEqual(body['window'], 'week')
        self.assertIn('detail', body)
        self.assertIsNotNone(body['resets_at'])

    def test_refuses_a_run_on_another_users_project(self):
        other = User.objects.create_user(username='other', password='pw123456')
        theirs = PMProject.objects.create(user=other, name='Theirs')
        token = Token.objects.create(user=self.user)
        resp = self.client.post(
            self.url, data=json.dumps({'message': 'hi', 'project_id': theirs.pk}),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Token {token.key}',
        )
        self.assertEqual(resp.status_code, 404)
        self.assertFalse(AgentConversation.objects.filter(project_id=theirs.pk).exists())

    def test_refuses_a_conversation_from_another_project_or_user(self):
        other = User.objects.create_user(username='other', password='pw123456')
        their_conv = AgentConversation.objects.create(
            user=other, model_name='gpt-5.6-terra', project_id=1, kind='lead')
        mine_elsewhere = PMProject.objects.create(user=self.user, name='Second')
        my_other_conv = AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra',
            project_id=mine_elsewhere.pk, kind='lead')
        token = Token.objects.create(user=self.user)
        for conv in (their_conv, my_other_conv):
            with self.subTest(conversation=conv.pk):
                resp = self.client.post(
                    self.url,
                    data=json.dumps({'message': 'hi', 'project_id': 1,
                                     'conversation_id': conv.pk}),
                    content_type='application/json',
                    HTTP_AUTHORIZATION=f'Token {token.key}',
                )
                self.assertEqual(resp.status_code, 404)


class ParallelRunCeilingTests(TestCase):
    """Subagents and the threads the user types in have separate budgets.

    Sharing one ceiling made the two compete: the lead's own in-flight run
    counted against the subagents it was dispatching (so the third of a
    three-way dispatch was refused at birth), and three working subagents
    locked the user out of their own main thread.
    """

    def setUp(self):
        self.user = User.objects.create_user(username='parallel', password='pw123456')
        self.token = Token.objects.create(user=self.user)
        PMProject.objects.create(id=1, user=self.user, name='Parallel')
        self.url = reverse('agent_stream')
        self.lead = AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra', project_id=1, kind='lead'
        )

    def _task(self, running=False):
        return AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra', project_id=1, kind='task',
            parent=self.lead, review_status='active',
            run_started_at=timezone.now() if running else None,
        )

    def _start(self, conversation):
        return self.client.post(
            self.url,
            data=json.dumps({
                'message': 'go', 'project_id': 1,
                'conversation_id': conversation.id,
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Token {self.token.key}',
        )

    def test_a_third_subagent_starts_while_the_lead_run_is_still_streaming(self):
        # The lead dispatches three jobs in one turn: its own run is still in
        # flight when the client fires them, and all three have to start.
        self.lead.run_started_at = timezone.now()
        self.lead.save(update_fields=['run_started_at'])
        self._task(running=True)
        self._task(running=True)

        with patch(
            'apps.Imagi.Build.api.views.ImagiAgentService.process_stream',
            side_effect=lambda **kwargs: _empty_stream(),
        ):
            resp = self._start(self._task())

        self.assertEqual(resp.status_code, 200)

    def test_the_main_thread_is_never_blocked_by_its_own_subagents(self):
        # Every subagent slot is taken. The user must still be able to talk to
        # the main agent — that thread is the one place they can steer any of
        # this from.
        for _ in range(MAX_CONCURRENT_TASK_RUNS_PER_USER):
            self._task(running=True)

        with patch(
            'apps.Imagi.Build.api.views.ImagiAgentService.process_stream',
            side_effect=lambda **kwargs: _empty_stream(),
        ):
            resp = self._start(self.lead)

        self.assertEqual(resp.status_code, 200)

    def test_a_subagent_past_the_ceiling_is_told_to_wait_its_turn(self):
        for _ in range(MAX_CONCURRENT_TASK_RUNS_PER_USER):
            self._task(running=True)

        resp = self._start(self._task())

        self.assertEqual(resp.status_code, 429)
        body = resp.json()
        self.assertEqual(body['error'], 'too_many_concurrent_runs')
        # The client re-queues a refused subagent rather than telling the user
        # anything, so it has to be able to tell the two budgets apart.
        self.assertEqual(body['scope'], 'task')

    def test_several_subagents_run_at_once_below_the_ceiling(self):
        for _ in range(MAX_CONCURRENT_TASK_RUNS_PER_USER - 1):
            self._task(running=True)

        with patch(
            'apps.Imagi.Build.api.views.ImagiAgentService.process_stream',
            side_effect=lambda **kwargs: _empty_stream(),
        ):
            resp = self._start(self._task())

        self.assertEqual(resp.status_code, 200)


class ProjectBusyGuardTests(TestCase):
    """The one-run-per-project guard behind the stream endpoint's 409."""

    def setUp(self):
        self.user = User.objects.create_user(username='busy', password='pw123456')

    def _conversation(self, **kwargs):
        return AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-sol', project_id=1, **kwargs
        )

    def test_fresh_run_in_project_blocks(self):
        self._conversation(run_started_at=timezone.now())
        self.assertTrue(_project_has_running_conversation(self.user, 1))

    def test_stale_or_absent_run_does_not_block(self):
        # A crashed worker never clears run_started_at; the staleness window
        # keeps it from wedging the project forever.
        self._conversation(run_started_at=timezone.now() - timedelta(minutes=11))
        self._conversation()
        self.assertFalse(_project_has_running_conversation(self.user, 1))

    def test_conversation_being_started_is_excluded(self):
        running = self._conversation(run_started_at=timezone.now())
        self.assertFalse(
            _project_has_running_conversation(
                self.user, 1, exclude_conversation_id=running.id
            )
        )

    def test_other_projects_and_users_do_not_block(self):
        self._conversation(run_started_at=timezone.now())  # project 1
        other = User.objects.create_user(username='busy2', password='pw123456')
        AgentConversation.objects.create(
            user=other, model_name='gpt-5.6-sol', project_id=2,
            run_started_at=timezone.now(),
        )
        self.assertFalse(_project_has_running_conversation(self.user, 2))
        self.assertFalse(_project_has_running_conversation(other, 1))


class ConversationSummarySerializationTests(TestCase):
    """A task's closing summary travels whole to the dispatch card.

    last_message_preview is a list-row gist and stays tightly capped, but the
    main thread's dispatch card renders the finished task's sign-off (or a
    blocked task's question) in full — cutting the summary's last sentence
    off was exactly the complaint. That text travels separately, generously
    capped, as last_assistant_summary.
    """

    def setUp(self):
        self.user = User.objects.create_user(username='summarizer', password='pw123456')
        self.conversation = ImagiAgentService().create_conversation(
            self.user, 'gpt-5.6-terra', kind='task'
        )

    def test_summary_is_the_whole_sign_off_where_the_preview_clips(self):
        from apps.Imagi.Build.api.views import PREVIEW_LIMIT, _serialize_conversation

        sentence = (
            'Your site now has a contact page that checks addresses before '
            'sending, so you get fewer dead replies. '
        )
        sign_off = (sentence * 6).strip()  # comfortably past the preview cap
        self.assertGreater(len(sign_off), PREVIEW_LIMIT)
        AgentMessage.objects.create(
            conversation=self.conversation, role='assistant', content=sign_off
        )

        data = _serialize_conversation(self.conversation)
        self.assertEqual(data['last_assistant_summary'], sign_off)
        # The list-row preview stays clipped — the card must not rely on it.
        self.assertEqual(len(data['last_message_preview']), PREVIEW_LIMIT)

    def test_summary_tracks_the_last_assistant_message(self):
        from apps.Imagi.Build.api.views import _serialize_conversation

        AgentMessage.objects.create(
            conversation=self.conversation, role='assistant',
            content='Should the form email you or open a ticket?',
        )
        AgentMessage.objects.create(
            conversation=self.conversation, role='user', content='Email me.'
        )

        data = _serialize_conversation(self.conversation)
        # The preview follows the very last message (the user's answer); the
        # summary keeps pointing at what the agent last said.
        self.assertEqual(data['last_message_preview'], 'Email me.')
        self.assertEqual(
            data['last_assistant_summary'],
            'Should the form email you or open a ticket?',
        )

class ConversationMessagesMetadataTests(TestCase):
    """The messages endpoint returns persisted run metadata per message."""

    def setUp(self):
        self.user = User.objects.create_user(username='msguser', password='pw123456')
        self.client.force_login(self.user)

    def test_messages_include_metadata(self):
        conversation = ImagiAgentService().create_conversation(
            self.user, 'gpt-5.6-sol', project_id=1
        )
        AgentMessage.objects.create(conversation=conversation, role='user', content='hi')
        metadata = {
            'tool_calls': [{'name': 'edit_file', 'args': {'path': 'src/App.vue'}}],
            'files_changed': ['frontend/vuejs/src/App.vue'],
            'usage': {'input_tokens': 100, 'output_tokens': 10, 'cost_usd': 0.0009},
        }
        AgentMessage.objects.create(
            conversation=conversation, role='assistant', content='done',
            metadata=metadata,
        )

        resp = self.client.get(reverse('conversation_messages', args=[conversation.id]))

        self.assertEqual(resp.status_code, 200)
        messages = resp.json()
        self.assertIsNone(messages[0]['metadata'])
        self.assertEqual(messages[1]['metadata'], metadata)

    def test_after_id_returns_only_what_arrived_since(self):
        # How the main thread picks up reports its subagents filed while the
        # user was sitting in it: it asks for what is new rather than
        # refetching a transcript that may have a run streaming into it.
        conversation = ImagiAgentService().create_conversation(
            self.user, 'gpt-5.6-sol', project_id=1
        )
        seen = AgentMessage.objects.create(
            conversation=conversation, role='user', content='hi'
        )
        arrived = AgentMessage.objects.create(
            conversation=conversation, role='assistant', content='a subagent landed'
        )

        resp = self.client.get(
            reverse('conversation_messages', args=[conversation.id]),
            {'after_id': seen.id},
        )

        self.assertEqual(resp.status_code, 200)
        self.assertEqual([m['id'] for m in resp.json()], [arrived.id])

    def test_a_bad_after_id_is_rejected_rather_than_ignored(self):
        conversation = ImagiAgentService().create_conversation(
            self.user, 'gpt-5.6-sol', project_id=1
        )

        resp = self.client.get(
            reverse('conversation_messages', args=[conversation.id]),
            {'after_id': 'nope'},
        )

        self.assertEqual(resp.status_code, 400)


class ConversationTotalTokensTests(TestCase):
    """Serialized conversations aggregate token usage across their messages."""

    def setUp(self):
        self.user = User.objects.create_user(username='tokens', password='pw123456')
        self.client.force_login(self.user)

    def _conversation(self):
        return AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra', project_id=1
        )

    def test_total_tokens_sums_usage_across_messages(self):
        conversation = self._conversation()
        AgentMessage.objects.create(
            conversation=conversation, role='user', content='hi',
            metadata={'checkpoint': 'abc123'},  # non-usage metadata is ignored
        )
        AgentMessage.objects.create(
            conversation=conversation, role='assistant', content='one',
            metadata={'usage': {'input_tokens': 1000, 'output_tokens': 200}},
        )
        # A run whose usage was never captured contributes nothing.
        AgentMessage.objects.create(
            conversation=conversation, role='assistant', content='untracked',
        )
        AgentMessage.objects.create(
            conversation=conversation, role='assistant', content='two',
            metadata={'usage': {'input_tokens': 50, 'output_tokens': 5, 'cost_usd': 0.01}},
        )

        resp = self.client.get(
            reverse('conversations_list_create'), {'project_id': 1}
        )

        self.assertEqual(resp.status_code, 200)
        [conversation_data] = resp.json()
        self.assertEqual(conversation_data['total_tokens'], 1255)

    def test_total_tokens_null_when_no_message_has_usage(self):
        # Absent usage means unknown — null, never 0.
        conversation = self._conversation()
        AgentMessage.objects.create(conversation=conversation, role='user', content='hi')
        AgentMessage.objects.create(conversation=conversation, role='assistant', content='yo')

        resp = self.client.get(reverse('conversation_detail', args=[conversation.id]))

        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.json()['total_tokens'])


class CheckpointTests(TestCase):
    """Per-message checkpoints: stamp on the user message, restore rewinds
    files + conversation together."""

    def setUp(self):
        self.user = User.objects.create_user(username='ckpt', password='pw123456')
        self.client.force_login(self.user)
        # A real git repo the checkpoint/restore code can drive.
        self.repo = tempfile.mkdtemp(prefix='ckpt_repo_')
        self.addCleanup(lambda: shutil.rmtree(self.repo, ignore_errors=True))
        import subprocess
        subprocess.run(['git', 'init'], cwd=self.repo, capture_output=True, check=True)
        subprocess.run(['git', 'config', 'user.email', 't@t.co'], cwd=self.repo, capture_output=True, check=True)
        subprocess.run(['git', 'config', 'user.name', 'T'], cwd=self.repo, capture_output=True, check=True)

    def _write_commit(self, name, content, message):
        import subprocess
        with open(os.path.join(self.repo, name), 'w') as f:
            f.write(content)
        subprocess.run(['git', 'add', '.'], cwd=self.repo, capture_output=True, check=True)
        subprocess.run(['git', 'commit', '-m', message], cwd=self.repo, capture_output=True, check=True)
        return subprocess.run(
            ['git', 'rev-parse', 'HEAD'], cwd=self.repo, capture_output=True, text=True, check=True
        ).stdout.strip()

    def test_ensure_checkpoint_returns_head_when_clean(self):
        from apps.Imagi.Build.services.version_control_service import VersionControlService
        head = self._write_commit('a.txt', 'one', 'first')
        result = VersionControlService().ensure_checkpoint(self.repo, 'noop')
        # Nothing to commit → the checkpoint is the current HEAD.
        self.assertTrue(result['success'])
        self.assertEqual(result['commit_hash'], head)

    def test_ensure_checkpoint_commits_dirty_tree(self):
        from apps.Imagi.Build.services.version_control_service import VersionControlService
        head = self._write_commit('a.txt', 'one', 'first')
        with open(os.path.join(self.repo, 'a.txt'), 'w') as f:
            f.write('two')  # uncommitted change
        result = VersionControlService().ensure_checkpoint(self.repo, 'snapshot')
        self.assertTrue(result['success'])
        self.assertNotEqual(result['commit_hash'], head)  # a new commit captured it

    def _conversation_with_project(self):
        from apps.Imagi.ProjectManager.models import Project
        project = Project.objects.create(
            user=self.user, name='P', project_path=self.repo, is_active=True
        )
        conversation = AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-sol', project_id=project.id
        )
        return project, conversation

    def test_restore_rewinds_files_and_truncates_conversation(self):
        project, conversation = self._conversation_with_project()
        checkpoint = self._write_commit('page.txt', 'original', 'v1')
        self._write_commit('page.txt', 'edited by agent', 'v2')

        first = AgentMessage.objects.create(
            conversation=conversation, role='user', content='make a change',
            metadata={'checkpoint': checkpoint},
        )
        AgentMessage.objects.create(conversation=conversation, role='assistant', content='done')
        AgentMessage.objects.create(conversation=conversation, role='user', content='another')

        resp = self.client.post(
            reverse('conversation_restore_checkpoint', args=[conversation.id]),
            data={'message_id': first.id}, content_type='application/json',
        )

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['prompt'], 'make a change')
        # Files rewound to the checkpoint...
        with open(os.path.join(self.repo, 'page.txt')) as f:
            self.assertEqual(f.read(), 'original')
        # ...and the restored-to message plus everything after it are gone.
        self.assertEqual(conversation.messages.count(), 0)

    def test_restore_rejected_without_checkpoint(self):
        project, conversation = self._conversation_with_project()
        msg = AgentMessage.objects.create(
            conversation=conversation, role='user', content='no checkpoint here'
        )
        resp = self.client.post(
            reverse('conversation_restore_checkpoint', args=[conversation.id]),
            data={'message_id': msg.id}, content_type='application/json',
        )
        self.assertEqual(resp.status_code, 400)

    def test_restore_blocked_while_project_busy(self):
        project, conversation = self._conversation_with_project()
        checkpoint = self._write_commit('page.txt', 'original', 'v1')
        msg = AgentMessage.objects.create(
            conversation=conversation, role='user', content='x',
            metadata={'checkpoint': checkpoint},
        )
        # Another conversation in the same project is mid-run.
        AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-sol', project_id=project.id,
            run_started_at=timezone.now(),
        )
        resp = self.client.post(
            reverse('conversation_restore_checkpoint', args=[conversation.id]),
            data={'message_id': msg.id}, content_type='application/json',
        )
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json()['detail'], 'agent_busy')


class ComputeCostTests(SimpleTestCase):
    def test_bills_at_list_price_with_no_markup(self):
        # Opus 5.6: $4/M input + $20/M output
        self.assertEqual(compute_cost_usd('claude-opus-5-6', 1_000_000, 1_000_000), 24.0)
        # Haiku 5.5: $0.10/M input + $0.50/M output
        self.assertEqual(compute_cost_usd('claude-haiku-5-5', 500_000, 200_000), 0.15)
        # Sonnet 5.6: $2/M input + $10/M output
        self.assertEqual(compute_cost_usd('claude-sonnet-5-6', 1_000_000, 1_000_000), 12.0)
        # Fable 5.2: $8/M input + $40/M output
        self.assertEqual(compute_cost_usd('claude-fable-5-2', 1_000_000, 1_000_000), 48.0)

    def test_cached_input_bills_at_the_cached_rate(self):
        # An agent loop resends most of its prompt each turn; the provider
        # serves it from cache at a fraction of the input rate.
        # Opus 5.6: 900k cached at $0.20/M + 100k fresh at $4/M.
        self.assertEqual(compute_cost_usd('claude-opus-5-6', 1_000_000, 0, 900_000), 0.58)
        # Fable 5.2: 500k cached at $0.20/M + 500k fresh at $8/M.
        self.assertEqual(compute_cost_usd('claude-fable-5-2', 1_000_000, 0, 500_000), 4.1)
        # Sonnet 5.6: 900k cached at $0.10/M + 100k fresh at $2/M.
        self.assertEqual(compute_cost_usd('claude-sonnet-5-6', 1_000_000, 0, 900_000), 0.29)
        # Haiku 5.5: cached input is $0.01/M, or $0.05/M in a long request.
        self.assertEqual(compute_cost_usd('claude-haiku-5-5', 1_000_000, 0, 1_000_000), 0.01)
        self.assertEqual(
            compute_cost_usd(
                'claude-haiku-5-5', 1_000_000, 0, 1_000_000,
                long_context_input_tokens=1_000_000,
                long_context_cached_tokens=1_000_000,
            ),
            0.05,
        )
        # A cached count past the input it belongs to is capped, never negative.
        self.assertEqual(compute_cost_usd('claude-opus-5-6', 1_000_000, 0, 5_000_000), 0.2)

    def test_haiku_bills_long_prompts_at_its_long_context_rate(self):
        # Haiku 5.5 charges 5x for requests over 100K input tokens: 300k in
        # and 10k out, all from long requests, is $0.15 + $0.025.
        self.assertEqual(
            compute_cost_usd(
                'claude-haiku-5-5', 300_000, 10_000,
                long_context_input_tokens=300_000,
                long_context_output_tokens=10_000,
            ),
            0.175,
        )
        # Models without a long-context tier ignore the split.
        self.assertEqual(
            compute_cost_usd(
                'claude-opus-5-6', 1_000_000, 0,
                long_context_input_tokens=1_000_000,
            ),
            4.0,
        )

    def test_unknown_model_returns_none(self):
        self.assertIsNone(compute_cost_usd('gpt-oops', 1000, 1000))


class ModelRegistryTests(SimpleTestCase):
    """Four Claude tiers, Haiku to Fable, and four GPT tiers, Luna to Astra,
    each mapped to its real API id; retired GPT 5.6 ids resolve to the Claude
    model for their tier."""

    LINEUP = ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6', 'claude-fable-5-2']
    OPENAI_LINEUP = ['gpt-6-luna', 'gpt-6.1-terra', 'gpt-6.2-sol', 'gpt-6.3-astra']

    def test_each_tier_resolves_to_its_api_id(self):
        for model in self.LINEUP:
            with self.subTest(model=model):
                self.assertEqual(get_backend_model_id(model), model)
                self.assertEqual(get_model_provider(model), 'anthropic')
        for model in self.OPENAI_LINEUP:
            with self.subTest(model=model):
                self.assertEqual(get_backend_model_id(model), model)
                self.assertEqual(get_model_provider(model), 'openai')

    def test_retired_gpt_ids_resolve_to_their_successors(self):
        # Stored conversations and older tabs still carry these ids.
        self.assertEqual(get_backend_model_id('gpt-5.6-sol'), 'claude-opus-5-6')
        self.assertEqual(get_backend_model_id('gpt-5.6-terra'), 'claude-opus-5-6')
        self.assertEqual(get_backend_model_id('gpt-5.6-luna'), 'claude-haiku-5-5')
        # GPT 6 ids are offered again, so they are themselves.
        self.assertEqual(canonical_model_id('gpt-6.3-astra'), 'gpt-6.3-astra')
        # Superseded within a family: carried on by the newer model of the tier.
        self.assertEqual(canonical_model_id('gpt-6-astra'), 'gpt-6.3-astra')
        self.assertEqual(canonical_model_id('gpt-6.1-sol'), 'gpt-6.2-sol')
        self.assertEqual(canonical_model_id('claude-fable-5-1'), 'claude-fable-5-2')
        self.assertEqual(get_backend_model_id('claude-fable-5-1'), 'claude-fable-5-2')
        self.assertEqual(get_backend_model_id('gpt-6-astra'), 'gpt-6.3-astra')
        self.assertEqual(get_backend_model_id('claude-opus-5-5'), 'claude-opus-5-6')
        self.assertEqual(get_backend_model_id('claude-sonnet-5-5'), 'claude-sonnet-5-6')
        self.assertEqual(get_model_display_name('gpt-6.1-sol'), 'GPT 6.2 Sol')
        # Billed, named and served as the successor it now runs on.
        self.assertEqual(compute_cost_usd('gpt-5.6-terra', 1_000_000, 0), 4.0)
        self.assertEqual(get_model_display_name('gpt-5.6-terra'), 'Claude Opus 5.6')
        # GPT 6.1 Terra is its own model, not the retired 5.6 Terra.
        self.assertEqual(canonical_model_id('gpt-6.1-terra'), 'gpt-6.1-terra')
        self.assertEqual(get_model_display_name('gpt-6.1-terra'), 'GPT 6.1 Terra')
        self.assertEqual(get_model_provider('gpt-5.6-sol'), 'anthropic')
        # Still valid stored values on the conversation's model_name field.
        ids = [model_id for model_id, _ in get_model_choices()]
        self.assertIn('gpt-5.6-luna', ids)
        self.assertIn('gpt-6.2-sol', ids)

    def test_the_request_path_upgrades_a_retired_id(self):
        from apps.Imagi.Build.api.views import resolve_model
        self.assertEqual(resolve_model('gpt-5.6-luna'), 'claude-haiku-5-5')
        self.assertEqual(resolve_model('gpt-6-luna'), 'gpt-6-luna')
        self.assertEqual(resolve_model('claude-opus-5-6'), 'claude-opus-5-6')
        self.assertEqual(resolve_model('gpt-oops'), 'claude-opus-5-6')


class ReasoningEffortLadderTests(SimpleTestCase):
    """One ladder for every model: Claude's five effort levels. Off-ladder
    requests are re-seated, never passed through."""

    LADDER = ['low', 'medium', 'high', 'xhigh', 'max']
    REASONING_MODELS = (
        'claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6',
        'claude-fable-5-2', 'gpt-5.6-terra',
    )

    def test_on_ladder_effort_passes_through_for_every_model(self):
        for model in self.REASONING_MODELS:
            for effort in self.LADDER:
                with self.subTest(model=model, effort=effort):
                    self.assertEqual(resolve_reasoning_effort(model, effort), effort)

    def test_legacy_rungs_are_reseated_on_every_model(self):
        # An older client tab may still send the rungs the platform dropped.
        for model in self.REASONING_MODELS:
            with self.subTest(model=model):
                self.assertEqual(resolve_reasoning_effort(model, 'minimal'), 'low')
                self.assertEqual(resolve_reasoning_effort(model, 'none'), 'low')

    def test_unset_or_invalid_falls_back_to_default(self):
        for model in self.REASONING_MODELS:
            for effort in (None, '', 'bogus'):
                with self.subTest(model=model, effort=effort):
                    self.assertEqual(resolve_reasoning_effort(model, effort), 'medium')

    def test_unknown_model_has_no_effort(self):
        self.assertIsNone(resolve_reasoning_effort('gpt-oops', 'low'))

    def test_max_reaches_the_request_as_max(self):
        # Claude takes 'max' directly, so the top of the ladder is no longer
        # folded down to 'xhigh'.
        agent = create_coding_agent(model='claude-fable-5-2', reasoning_effort='max')
        self.assertEqual(agent.model_settings.reasoning.effort, 'max')


class RunBoundsHookTests(SimpleTestCase):
    """The cost and wall-clock bounds that stop a long run."""

    def _fire(self, hook, input_tokens=0, output_tokens=0, response=None):
        context = SimpleNamespace(
            usage=SimpleNamespace(
                input_tokens=input_tokens, output_tokens=output_tokens
            )
        )
        async_to_sync(hook.on_llm_end)(context, None, response)

    def _start_turn(self, hook):
        async_to_sync(hook.on_llm_start)(None, None, None, [])

    @staticmethod
    def _response_with_tool_call():
        return SimpleNamespace(output=[
            SimpleNamespace(type='reasoning'),
            SimpleNamespace(type='function_call'),
        ])

    def test_no_bounds_means_no_hook(self):
        self.assertIsNone(make_run_bounds_hook('gpt-5.6-sol'))

    def test_run_within_both_bounds_is_left_alone(self):
        hook = make_run_bounds_hook(
            'gpt-5.6-sol', budget_usd=10.0, deadline_at=time.monotonic() + 300
        )
        self._fire(hook, input_tokens=1000, output_tokens=100)

    def test_passed_deadline_stops_the_run(self):
        hook = make_run_bounds_hook(
            'gpt-5.6-sol', deadline_at=time.monotonic() - 1
        )
        with self.assertRaises(RunDeadlineExceeded):
            self._fire(hook)

    def test_deadline_is_checked_before_cost(self):
        # A run that is both over time and over budget reports the deadline:
        # for the initial build, time is the bound that matters.
        hook = make_run_bounds_hook(
            'gpt-5.6-sol', budget_usd=0.01, deadline_at=time.monotonic() - 1
        )
        with self.assertRaises(RunDeadlineExceeded):
            self._fire(hook, input_tokens=1_000_000, output_tokens=1_000_000)

    def test_spent_budget_stops_the_run(self):
        hook = make_run_bounds_hook('gpt-5.6-sol', budget_usd=1.0)
        with self.assertRaises(RunBudgetExceeded):
            self._fire(hook, input_tokens=1_000_000, output_tokens=0)

    def test_budget_counts_cached_input_at_the_cached_rate(self):
        # 1M input on Opus 5.6 is $4 fresh but $0.20 from cache: a $1 budget
        # stops the first run and lets the cached one carry on.
        hook = make_run_bounds_hook('claude-opus-5-6', budget_usd=1.0)
        context = SimpleNamespace(usage=SimpleNamespace(
            input_tokens=1_000_000,
            output_tokens=0,
            input_tokens_details=SimpleNamespace(cached_tokens=1_000_000),
        ))
        async_to_sync(hook.on_llm_end)(context, None, None)
        with self.assertRaises(RunBudgetExceeded):
            self._fire(hook, input_tokens=1_000_000, output_tokens=0)

    def test_hook_keeps_the_latest_usage_reading(self):
        # A run the hook stops loses the SDK result that carries its usage;
        # the caller meters it from the hook's last reading instead.
        hook = make_run_bounds_hook(
            'gpt-5.6-sol', deadline_at=time.monotonic() + 300
        )
        self.assertIsNone(hook.last_usage)
        self._fire(hook, input_tokens=1000, output_tokens=100)
        self.assertEqual(hook.last_usage.output_tokens, 100)
        # A start-of-turn call carrying no context keeps the last reading.
        self._start_turn(hook)
        self.assertEqual(hook.last_usage.output_tokens, 100)

    def test_usage_is_read_on_the_turn_that_passes_the_deadline(self):
        # The turn that overshoots is the one holding most of the tokens.
        hook = make_run_bounds_hook(
            'gpt-5.6-sol', deadline_at=time.monotonic() - 1
        )
        with self.assertRaises(RunDeadlineExceeded):
            self._fire(hook, input_tokens=4000, output_tokens=3000)
        self.assertEqual(hook.last_usage.input_tokens, 4000)
        self.assertEqual(hook.last_usage.output_tokens, 3000)

    def test_pending_tool_calls_run_before_the_stop(self):
        # The turn that ends over the deadline is usually the turn that wrote
        # the page. Stopping on the spot would discard it, so its tool calls
        # are executed and the run stops before the next model turn instead.
        hook = make_run_bounds_hook(
            'gpt-5.6-sol', deadline_at=time.monotonic() - 1
        )
        self._fire(hook, response=self._response_with_tool_call())
        with self.assertRaises(RunDeadlineExceeded):
            self._start_turn(hook)

    def test_stop_is_deferred_only_past_the_bound(self):
        hook = make_run_bounds_hook(
            'gpt-5.6-sol', deadline_at=time.monotonic() + 300
        )
        self._fire(hook, response=self._response_with_tool_call())
        self._start_turn(hook)

    def test_a_deferred_stop_still_fires_without_on_llm_start(self):
        # Belt and braces for an SDK that never calls on_llm_start: the next
        # turn's end raises rather than letting the run continue unbounded.
        hook = make_run_bounds_hook(
            'gpt-5.6-sol', deadline_at=time.monotonic() - 1
        )
        self._fire(hook, response=self._response_with_tool_call())
        with self.assertRaises(RunDeadlineExceeded):
            self._fire(hook, response=self._response_with_tool_call())


class InitialBuildAgentTests(SimpleTestCase):
    """The first-build role's own configuration, which trades depth for speed."""

    def test_initial_build_has_no_helper_tools(self):
        # A search can eat a large share of a half-minute budget, and its
        # schema costs every later turn prompt tokens.
        agent = create_coding_agent(kind='initial_build')
        names = {getattr(tool, 'name', '') for tool in agent.tools}
        self.assertFalse({'web_search', 'explore_project'} & names, names)

    def test_initial_build_can_still_write_files(self):
        agent = create_coding_agent(kind='initial_build')
        names = {getattr(tool, 'name', '') for tool in agent.tools}
        self.assertTrue({'create_file', 'update_file'} <= names, names)

    def test_prompt_quotes_the_real_time_budget(self):
        # The agent paces itself by the number in its prompt, so that number is
        # read from the same setting that stops the run.
        self.assertIn(
            f"about {INITIAL_BUILD_TIME_BUDGET_S} seconds",
            INITIAL_BUILD_INSTRUCTIONS,
        )

    def test_initial_build_runs_at_its_configured_effort(self):
        # Set explicitly for the role, so a per-request effort meant for the
        # interactive builders cannot slow the first build down.
        agent = create_coding_agent(
            kind='initial_build', reasoning_effort='xhigh'
        )
        self.assertEqual(
            agent.model_settings.reasoning.effort, INITIAL_BUILD_REASONING_EFFORT
        )

class PromptSizeTests(SimpleTestCase):
    """The prompts stay minimal: what Imagi is, the agent's role and the
    user's project. How to use each tool lives in the tool's own description.
    Ceilings, so growth is a choice."""

    def test_each_role_prompt_stays_under_its_ceiling(self):
        from apps.Imagi.Build.services.coding_agent import (
            CODING_AGENT_INSTRUCTIONS, TASK_SIGN_OFF,
        )

        for name, prompt, ceiling in (
            ('chat', CODING_AGENT_INSTRUCTIONS, 1_000),
            ('lead', LEAD_AGENT_INSTRUCTIONS, 2_400),
            ('task', TASK_AGENT_INSTRUCTIONS + TASK_SIGN_OFF, 1_750),
            ('initial build', INITIAL_BUILD_INSTRUCTIONS, 1_200),
        ):
            with self.subTest(role=name):
                self.assertLess(len(prompt), ceiling, f"{name} prompt is {len(prompt)} chars")

    def test_the_first_build_carries_no_general_project_guidance(self):
        # A first build rewrites one already-routed file; the stack and
        # prebuilt-areas guidance the other roles need is dead weight on its clock.
        from apps.Imagi.Build.services.coding_agent import APP_GUIDANCE

        self.assertNotIn(APP_GUIDANCE, INITIAL_BUILD_INSTRUCTIONS)


class SystemPromptAssemblyTests(SimpleTestCase):
    """What each role's prompt holds once a run's context is added."""

    def _prompt(self, kind, **context):
        from agents import RunContextWrapper

        agent = create_coding_agent(kind=kind)
        ctx = AgentContext(user_id=1, project_id=1, conversation_kind=kind, **context)
        return agent.instructions(RunContextWrapper(context=ctx), agent)

    PROJECT = dict(
        project_name='Harbor Bakery',
        project_description='A neighborhood bakery site.',
        project_app_details='Customers preorder cakes for pickup.',
        project_design='Warm, cream and brown, friendly.',
    )

    def test_the_coordinator_and_threads_know_the_user_s_app(self):
        # What the founder wrote at project creation: the name, what the app
        # is, how it works and how it should look.
        for kind in ('lead', 'task'):
            prompt = self._prompt(kind, **self.PROJECT)
            for value in self.PROJECT.values():
                with self.subTest(kind=kind, value=value):
                    self.assertIn(value, prompt)
            self.assertIn('How it works: Customers preorder cakes', prompt)
            self.assertIn('Look and feel: Warm', prompt)

    def test_blank_project_fields_are_left_out(self):
        prompt = self._prompt('lead', project_name='Harbor Bakery')
        self.assertIn('Name: Harbor Bakery', prompt)
        self.assertNotIn('How it works', prompt)
        self.assertNotIn('Look and feel', prompt)

    def test_the_first_build_prompt_takes_no_run_context(self):
        # Its brief already carries the business.
        self.assertEqual(
            self._prompt('initial_build', **self.PROJECT), INITIAL_BUILD_INSTRUCTIONS
        )

    def test_a_thread_s_prompt_ends_with_how_it_signs_off(self):
        # The last instruction is the one that has to survive a long run: the
        # final message is the summary card the user reads.
        from apps.Imagi.Build.services.coding_agent import TASK_SIGN_OFF

        self.assertTrue(self._prompt('task', **self.PROJECT).endswith(TASK_SIGN_OFF))

    def test_the_coordinator_sees_its_threads(self):
        roster = 'Your threads (the number is what message_task takes):\n- 412 "Menu"'
        self.assertIn(roster, self._prompt('lead', task_roster=roster))


class ServiceTierTests(TestCase):
    """OpenAI's Fast and Ultrafast tiers: asked for only on a model that has
    them, saved on the conversation, and billed at 2x and 6x."""

    def test_tiers_price_at_their_multiplier(self):
        from apps.Imagi.Build.services.models_service import pricing_model_id

        standard = compute_cost_usd('gpt-6.2-sol', 1_000_000, 1_000_000)
        self.assertEqual(standard, 12.0)
        self.assertEqual(compute_cost_usd(pricing_model_id('gpt-6.2-sol', 'fast'), 1_000_000, 1_000_000), 24.0)
        self.assertEqual(compute_cost_usd(pricing_model_id('gpt-6.2-sol', 'ultrafast'), 1_000_000, 1_000_000), 72.0)
        # Terra: $1/$5 standard, Fast at twice that, and no Ultrafast.
        self.assertEqual(compute_cost_usd('gpt-6.1-terra', 1_000_000, 1_000_000), 6.0)
        self.assertEqual(compute_cost_usd(pricing_model_id('gpt-6.1-terra', 'fast'), 1_000_000, 1_000_000), 12.0)
        self.assertEqual(pricing_model_id('gpt-6.1-terra', 'ultrafast'), 'gpt-6.1-terra')
        # Astra 6.3: $8/$40 standard, Fast only (OpenAI offers no Ultrafast on it).
        self.assertEqual(compute_cost_usd('gpt-6.3-astra', 1_000_000, 1_000_000), 48.0)
        self.assertEqual(compute_cost_usd(pricing_model_id('gpt-6.3-astra', 'fast'), 1_000_000, 1_000_000), 96.0)
        self.assertEqual(pricing_model_id('gpt-6.3-astra', 'ultrafast'), 'gpt-6.3-astra')
        # Luna has no Ultrafast, and Claude has neither.
        self.assertEqual(pricing_model_id('gpt-6-luna', 'ultrafast'), 'gpt-6-luna')
        self.assertEqual(pricing_model_id('claude-opus-5-6', 'fast'), 'claude-opus-5-6')

    def test_long_context_rates_apply_on_a_tier_too(self):
        from apps.Imagi.Build.services.models_service import long_context_threshold

        self.assertEqual(long_context_threshold('gpt-6.2-sol:ultrafast'), 272_000)
        cost = compute_cost_usd(
            'gpt-6.2-sol:ultrafast', 300_000, 0, long_context_input_tokens=300_000,
        )
        self.assertEqual(cost, 7.2)  # 0.3M at $4 long context, times 6

    def test_the_agent_asks_for_a_tier_only_on_a_model_that_has_it(self):
        sol = create_coding_agent('gpt-6.2-sol', 'low', kind='chat', service_tier='ultrafast')
        self.assertEqual(sol.model_settings.extra_args, {'service_tier': 'ultrafast'})
        luna = create_coding_agent('gpt-6-luna', 'low', kind='chat', service_tier='ultrafast')
        self.assertIsNone(luna.model_settings.extra_args)
        opus = create_coding_agent('claude-opus-5-6', 'low', kind='chat', service_tier='fast')
        self.assertIsNone(opus.model_settings.extra_args)

    def test_openai_effort_tops_out_at_xhigh(self):
        self.assertEqual(resolve_reasoning_effort('gpt-6.3-astra', 'max'), 'xhigh')
        self.assertEqual(resolve_reasoning_effort('gpt-6.3-astra', 'high'), 'high')
        self.assertEqual(resolve_reasoning_effort('claude-opus-5-6', 'max'), 'max')

    def test_the_composer_s_tier_is_saved_and_priced(self):
        user = User.objects.create_user(username='tiers', password='pw123456')
        conversation = AgentConversation.objects.create(user=user, model_name='gpt-6.2-sol', kind='lead')
        service = ImagiAgentService(model='gpt-6.2-sol', service_tier='fast')
        service._prepare_run('Hi', user, conversation_id=conversation.id)
        conversation.refresh_from_db()
        self.assertEqual(conversation.service_tier, 'fast')
        self.assertEqual(service._pricing_model(), 'gpt-6.2-sol:fast')

        # A run that names none (a thread the server started) keeps it.
        later = ImagiAgentService(model='gpt-6.2-sol')
        later._prepare_run('Again', user, conversation_id=conversation.id)
        self.assertEqual(later._pricing_model(), 'gpt-6.2-sol:fast')

        # Switching to a Claude model prices at the standard rate.
        claude = ImagiAgentService(model='claude-opus-5-6')
        claude._prepare_run('Now Claude', user, conversation_id=conversation.id)
        self.assertEqual(claude._pricing_model(), 'claude-opus-5-6')


class ResponsesWebSocketTests(TestCase):
    """GPT runs reach OpenAI over one WebSocket per run, as OpenAI recommends
    for its fast tiers; Claude runs and the http setting leave the SDK's
    default HTTPS transport in place."""

    def test_a_gpt_run_gets_its_own_websocket_provider(self):
        from agents.models.openai_responses import OpenAIResponsesWSModel
        from apps.Imagi.Build.services.openai_transport import websocket_provider_for

        first = websocket_provider_for('gpt-6.2-sol')
        second = websocket_provider_for('gpt-6.2-sol')
        self.assertIsNot(first, second)  # concurrent runs never share a socket

        async def resolve():
            return first.get_model('gpt-6.2-sol')

        with patch.dict(os.environ, {'OPENAI_API_KEY': 'sk-test'}):
            self.assertIsInstance(async_to_sync(resolve)(), OpenAIResponsesWSModel)

    def test_claude_and_the_http_setting_keep_the_default_transport(self):
        from apps.Imagi.Build.services.openai_transport import websocket_provider_for

        self.assertIsNone(websocket_provider_for('claude-opus-5-6'))
        self.assertIsNone(websocket_provider_for(None))
        with patch.dict(os.environ, {'OPENAI_RESPONSES_TRANSPORT': 'http'}):
            self.assertIsNone(websocket_provider_for('gpt-6.2-sol'))

    def test_a_blocking_run_hands_the_sdk_its_provider_and_closes_it(self):
        user = User.objects.create_user(username='ws', password='pw123456')
        conversation = AgentConversation.objects.create(
            user=user, model_name='gpt-6.2-sol', kind='lead',
        )
        service = ImagiAgentService(model='gpt-6.2-sol', service_tier='ultrafast')
        provider = object()
        seen = {}

        def run_sync(*args, **kwargs):
            seen['provider'] = kwargs['run_config'].model_provider
            raise RuntimeError('stop here')

        with patch.object(
            service, '_prepare_run',
            return_value=(conversation, SimpleNamespace(), [{'role': 'user', 'content': 'go'}]),
        ), patch(
            'apps.Imagi.Build.services.base_agent.websocket_provider_for', return_value=provider,
        ), patch(
            'apps.Imagi.Build.services.base_agent.close_provider_sync',
        ) as close, patch(
            'apps.Imagi.Build.services.base_agent.Runner.run_sync', side_effect=run_sync,
        ):
            service.process(user_input='go', user=user, project_id=1, conversation_id=conversation.id)

        self.assertIs(seen['provider'], provider)
        close.assert_called_once_with(provider)

    def test_the_sync_close_runs_on_the_loop_run_sync_used(self):
        import asyncio
        from unittest.mock import AsyncMock
        from apps.Imagi.Build.services.openai_transport import close_provider_sync

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            provider = SimpleNamespace(aclose=AsyncMock())
            close_provider_sync(provider)
            provider.aclose.assert_awaited_once()
        finally:
            asyncio.set_event_loop(None)
            loop.close()


class BuildModelSettingsTests(SimpleTestCase):
    """Request-level settings that ride on every model call."""

    def test_service_tier_rides_in_extra_args(self):
        settings_ = build_model_settings('low', service_tier='priority')
        self.assertEqual(settings_.extra_args, {'service_tier': 'priority'})
        self.assertEqual(settings_.reasoning.effort, 'low')

    def test_no_service_tier_means_no_extra_args(self):
        # Absent, not {}: the SDK merges extra_args into every request, and
        # an empty dict is a needless key on each one.
        self.assertIsNone(build_model_settings('low').extra_args)

    def test_stateless_turns_off_storage_and_returns_reasoning_encrypted(self):
        # OpenAI rejects replayed reasoning items under store=true, so GPT
        # runs keep nothing server-side and carry reasoning forward encrypted.
        settings_ = build_model_settings('xhigh', stateless=True)
        self.assertIs(settings_.store, False)
        self.assertEqual(settings_.response_include, ['reasoning.encrypted_content'])
        self.assertEqual(settings_.reasoning.effort, 'xhigh')

    def test_settings_are_stateful_by_default(self):
        settings_ = build_model_settings('low')
        self.assertIsNone(settings_.store)
        self.assertIsNone(settings_.response_include)

    def test_gpt_agents_run_stateless_and_claude_agents_do_not(self):
        from apps.Imagi.Build.services.coding_agent import create_coding_agent
        for kind in ('chat', 'task', 'lead', 'initial_build'):
            gpt = create_coding_agent('gpt-6-luna', 'xhigh', kind=kind).model_settings
            self.assertIs(gpt.store, False, kind)
            self.assertEqual(gpt.response_include, ['reasoning.encrypted_content'], kind)
            claude = create_coding_agent('claude-opus-5-6', 'high', kind=kind).model_settings
            self.assertIsNone(claude.store, kind)
            self.assertIsNone(claude.response_include, kind)

    def test_every_model_but_haiku_falls_back_on_a_refusal(self):
        for model, expected in (
            ('claude-haiku-5-5', False),
            ('claude-sonnet-5-6', True),
            ('claude-opus-5-6', True),
            ('claude-fable-5-2', True),
        ):
            with self.subTest(model=model):
                agent = create_coding_agent(model=model)
                self.assertEqual(agent.model.refusal_fallback, expected)


class UsagePayloadTests(SimpleTestCase):
    """The metered shape of an SDK usage reading."""

    def test_cached_input_from_the_reading_is_priced_at_the_cached_rate(self):
        reading = SimpleNamespace(
            input_tokens=100_000,
            output_tokens=1_000,
            input_tokens_details=SimpleNamespace(cached_tokens=90_000),
        )
        payload = usage_payload(reading, 'claude-opus-5-6')
        # 10k fresh at $4/M + 90k cached at $0.20/M + 1k out at $20/M.
        self.assertEqual(payload['cost_usd'], 0.078)
        self.assertEqual(payload['input_tokens'], 100_000)

    def test_nothing_tracked_is_unknown_not_free(self):
        self.assertIsNone(usage_payload(None, 'gpt-5.6-terra'))
        self.assertIsNone(usage_payload(
            SimpleNamespace(input_tokens=0, output_tokens=0), 'gpt-5.6-terra'
        ))


class LeadAgentConfigurationTests(SimpleTestCase):
    """The coordinator role's own configuration."""

    def test_the_lead_calls_its_tools_one_at_a_time(self):
        # dispatch_task creates a subagent that starts editing the project, and
        # the model cannot see that until the call returns. Left parallel, one
        # assistant message can carry the same dispatch twice — two subagents
        # on one job, each merging over the other.
        agent = create_coding_agent(kind='lead')
        self.assertIs(agent.model_settings.parallel_tool_calls, False)

    def test_builders_still_call_tools_in_parallel(self):
        # Their tools read and edit files; batching those is the whole point.
        for kind in ('chat', 'task', 'initial_build'):
            agent = create_coding_agent(kind=kind)
            self.assertIsNot(agent.model_settings.parallel_tool_calls, False, kind)

    def test_the_lead_can_follow_up_with_a_subagent_it_already_has(self):
        # A follow-up goes to the thread already doing the work; the lead
        # needs a tool for that.
        agent = create_coding_agent(kind='lead')
        names = {tool.name for tool in agent.tools}
        self.assertIn('dispatch_task', names)
        self.assertIn('message_task', names)

    def test_only_the_lead_messages_subagents(self):
        for kind in ('chat', 'task', 'initial_build'):
            agent = create_coding_agent(kind=kind)
            self.assertNotIn('message_task', {tool.name for tool in agent.tools}, kind)

class LeadDispatchClaimTests(SimpleTestCase):
    """The predicate behind the unbacked-kickoff guard."""

    def setUp(self):
        self.lead = SimpleNamespace(id=1, kind='lead')
        self.context = AgentContext(user_id=1, project_id=1, conversation_kind='lead')

    def test_kickoff_claims_without_a_dispatch_are_caught(self):
        for text in (
            # The observed failure, verbatim shape (dev conversation 69).
            "Done — I've kicked off a subagent to add a concise note about "
            "free local delivery on orders over $40 to the Home page. I'll "
            "report back once it's complete.",
            "On it — kicking off a subagent to redesign your home page.",
            "Handing that to a subagent now.",
            "I've dispatched a background task for this.",
            "Spinning up a background job to fix the nav.",
        ):
            self.assertTrue(
                lead_claims_unmade_dispatch(self.lead, self.context, text), text
            )

    def test_follow_up_claims_without_a_hand_off_are_caught(self):
        for text in (
            "I'm putting a subagent on your home page now.",
            "I passed that on to the subagent already working on your menu.",
            "Sent it to the subagent on your booking page.",
            # Subagents are called threads now; the same claims in the new
            # words are just as unbacked.
            "I'm starting a thread on your home page now.",
            "I passed that on to the thread already working on your menu.",
        ):
            self.assertTrue(
                lead_claims_unmade_dispatch(self.lead, self.context, text), text
            )

    def test_status_answers_that_mention_a_subagent_pass(self):
        # The lead answers "where are we?" from its roster, and naming the
        # subagent doing a job claims no new work. Caught, these spent a
        # corrective turn and could end in the "nothing was dispatched" note.
        for text in (
            "The subagent on your menu is still working on it.",
            "Your booking page subagent is waiting on you: which days are you open?",
            "Two background tasks are finished and one is still going.",
            "The thread on your menu is still working on it.",
            "You can open that thread and reply to it there.",
        ):
            self.assertFalse(
                lead_claims_unmade_dispatch(self.lead, self.context, text), text
            )

    def test_plain_replies_pass(self):
        for text in (
            "The hero heading is a rich coffee brown (around #4B3221).",
            "Quick check: which page should the note go on?",
            "Your app has three pages: home, about and contact.",
            "",
            None,
        ):
            self.assertFalse(
                lead_claims_unmade_dispatch(self.lead, self.context, text), text
            )

    def test_a_backed_claim_passes(self):
        self.context.dispatched_tasks.append(
            {'conversation_id': 99, 'title': 'Add note', 'brief': 'add the note'}
        )
        self.assertFalse(lead_claims_unmade_dispatch(
            self.lead, self.context, "On it — kicked off a subagent to add the note."
        ))

    def test_the_acknowledgement_the_prompt_asks_for_is_not_a_false_claim(self):
        # The lead is told to answer a hand-off with one short line naming the
        # subagent, so the guard has to read those as backed rather than
        # spending a corrective turn on every dispatch that worked.
        self.context.dispatched_tasks.append(
            {'conversation_id': 99, 'title': 'Home page', 'brief': 'redo the home page'}
        )
        for text in (
            "I'm putting a subagent on your home page now.",
            "Handing this to a subagent — it's on your contact form.",
        ):
            self.assertFalse(
                lead_claims_unmade_dispatch(self.lead, self.context, text), text
            )

    def test_only_lead_replies_are_guarded(self):
        # Builders talk about their own work directly; "kicked off" in a chat
        # or task reply claims nothing about dispatching.
        for kind in ('chat', 'task', None):
            conversation = SimpleNamespace(id=1, kind=kind)
            self.assertFalse(lead_claims_unmade_dispatch(
                conversation, self.context, "Kicked off a subagent."
            ), kind)


class LeadDispatchGuardTests(TestCase):
    """The run loop's server-side guard for the unbacked-kickoff reply.

    Reproduced on dev conversation 69: the lead answered "Done — I've kicked
    off a subagent to add a concise note…" while making no dispatch_task call,
    so no task conversation existed and the request silently went nowhere.
    The guard gives the model one corrective turn to make the real call, and
    if it still claims without dispatching, persists an honest failure note.
    """

    CLAIM = "Done — I've kicked off a subagent to add the delivery note."

    def setUp(self):
        self.user = User.objects.create_user(username='leadguard', password='pw123456')
        self.service = ImagiAgentService()
        self.conversation = SimpleNamespace(id=69, kind='lead')
        self.context = AgentContext(
            user_id=self.user.id, project_id=1, conversation_kind='lead'
        )
        self.persisted = []
        self.service._prepare_run = lambda **kwargs: (
            self.conversation,
            self.context,
            [{'role': 'user', 'content': kwargs['user_input']}],
        )
        self.service.add_assistant_message = (
            lambda conv, content, metadata=None: self.persisted.append(content)
        )

    def _dispatching_run(self, text):
        """A fake retry run that actually stages a task, like dispatch_task."""
        context = self.context

        class Dispatching(_FakeStreamedRun):
            async def stream_events(inner):
                context.dispatched_tasks.append(
                    {'conversation_id': 89, 'title': 'Add note', 'brief': 'add the note'}
                )
                for event in inner._events:
                    yield event

        return Dispatching([_delta_event(text)], final_output=text)

    async def _collect(self):
        return [
            event async for event in self.service.process_stream(
                user_input='Add a delivery note to the home page.',
                user=self.user, project_id=1,
            )
        ]

    def _run(self, runs):
        with patch.object(type(self.service), 'agent', new_callable=PropertyMock) as mock_agent, \
                patch('apps.Imagi.Build.services.base_agent.Runner') as mock_runner:
            mock_agent.return_value = SimpleNamespace()
            mock_runner.run_streamed.side_effect = runs
            events = async_to_sync(self._collect)()
            return events, mock_runner

    def test_unbacked_claim_gets_a_corrective_turn_that_dispatches(self):
        confirmation = 'On it — kicked off a subagent to add the delivery note.'
        events, runner = self._run([
            _FakeStreamedRun([_delta_event(self.CLAIM)], final_output=self.CLAIM),
            self._dispatching_run(confirmation),
        ])

        self.assertEqual(runner.run_streamed.call_count, 2)
        # The corrective turn carries the false reply and the retry prompt.
        retry_input = runner.run_streamed.call_args_list[1][1]['input']
        self.assertEqual(
            retry_input[-2], {'role': 'assistant', 'content': self.CLAIM}
        )
        self.assertEqual(
            retry_input[-1], {'role': 'user', 'content': LEAD_DISPATCH_RETRY_PROMPT}
        )
        # The retry's (now backed) confirmation is what the thread keeps.
        done = events[-1]
        self.assertEqual(done['type'], 'done')
        self.assertEqual(done['response'], confirmation)
        self.assertEqual(done['dispatched_tasks'], self.context.dispatched_tasks)
        self.assertEqual(self.persisted, [confirmation])

    def test_persistent_false_claim_is_replaced_with_honest_note(self):
        events, runner = self._run([
            _FakeStreamedRun([], final_output=self.CLAIM),
            _FakeStreamedRun([], final_output='Kicked off a subagent to handle it.'),
        ])

        self.assertEqual(runner.run_streamed.call_count, 2)
        # The false promise never lands in the transcript; the honest note
        # does, and it also reaches the live stream.
        self.assertEqual(self.persisted, [LEAD_DISPATCH_FAILED_NOTE])
        self.assertEqual(events[-1]['response'], LEAD_DISPATCH_FAILED_NOTE)
        self.assertIn(
            '\n\n' + LEAD_DISPATCH_FAILED_NOTE,
            [e.get('text') for e in events if e['type'] == 'delta'],
        )

    def test_backed_dispatch_runs_once(self):
        confirmation = 'On it — kicked off a subagent to add the delivery note.'
        events, runner = self._run([self._dispatching_run(confirmation)])

        self.assertEqual(runner.run_streamed.call_count, 1)
        self.assertEqual(events[-1]['response'], confirmation)
        self.assertEqual(self.persisted, [confirmation])

    def test_plain_lead_reply_runs_once(self):
        reply = 'Your home page has a hero, a menu and an FAQ section.'
        events, runner = self._run([_FakeStreamedRun([], final_output=reply)])

        self.assertEqual(runner.run_streamed.call_count, 1)
        self.assertEqual(self.persisted, [reply])


class CappedRunNoteTests(SimpleTestCase):
    """What a capped run tells the user it built.

    A time-bounded first build ends at its cap as a matter of course, so this
    note is the normal completion message in the subagent's thread — read by
    the app's owner, so it names pages and never the files behind them.
    """

    def test_note_names_the_pages_that_were_built(self):
        note = _capped_run_note([
            'frontend/vuejs/src/apps/home/views/HomeView.vue',
            'frontend/vuejs/src/apps/home/views/ContactUsView.vue',
        ])
        self.assertIn('Home and Contact Us', note)
        self.assertNotIn('.vue', note)
        self.assertNotIn('frontend', note)

    def test_supporting_files_are_not_named(self):
        note = _capped_run_note([
            'frontend/vuejs/src/apps/home/views/HomeView.vue',
            'frontend/vuejs/src/apps/home/router/index.ts',
            'backend/django/apps/home/models.py',
        ])
        self.assertIn('Home page is built', note)
        self.assertIn('holds them together', note)
        self.assertNotIn('router', note)
        self.assertNotIn('models', note)

    def test_a_build_with_no_finished_page_says_so(self):
        note = _capped_run_note(['frontend/vuejs/src/apps/home/router/index.ts'])
        self.assertIn('groundwork', note)
        self.assertNotIn('router', note)

    def test_long_page_lists_are_summarized(self):
        files = [f'frontend/vuejs/src/apps/home/views/Page{i}View.vue' for i in range(20)]
        note = _capped_run_note(files)
        self.assertIn('Page0', note)
        self.assertIn(f'and {20 - CAPPED_NOTE_MAX_PAGES} more pages are built', note)

    def test_a_run_that_built_nothing_says_so(self):
        # Must not claim work it did not do — this is the message the user reads.
        note = _capped_run_note([])
        self.assertIn('ran out of build time', note)
        self.assertNotIn("here's what", note.lower())


class ProjectMemoryTests(SimpleTestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='agents_memory_')
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))

    def _write(self, name, content):
        with open(os.path.join(self.root, name), 'w', encoding='utf-8') as f:
            f.write(content)

    def test_returns_none_without_memory_file(self):
        self.assertIsNone(load_project_memory(self.root))
        self.assertIsNone(load_project_memory(None))
        self.assertIsNone(load_project_memory('/nonexistent/path'))

    def test_loads_agents_md(self):
        self._write('AGENTS.md', 'Always use TypeScript.')
        memory = load_project_memory(self.root)
        self.assertIn('AGENTS.md', memory)
        self.assertIn('Always use TypeScript.', memory)

    def test_agents_md_wins_over_claude_md(self):
        self._write('AGENTS.md', 'from agents file')
        self._write('CLAUDE.md', 'from claude file')
        memory = load_project_memory(self.root)
        self.assertIn('from agents file', memory)
        self.assertNotIn('from claude file', memory)

    def test_falls_back_to_claude_md(self):
        self._write('CLAUDE.md', 'claude instructions')
        memory = load_project_memory(self.root)
        self.assertIn('claude instructions', memory)

    def test_truncates_oversized_memory(self):
        self._write('AGENTS.md', 'y' * (PROJECT_MEMORY_MAX_CHARS + 500))
        memory = load_project_memory(self.root)
        self.assertIn('[truncated]', memory)
        self.assertLess(len(memory), PROJECT_MEMORY_MAX_CHARS + 200)


class MessagePreviewTests(SimpleTestCase):
    """The one-line gist the main thread's dispatch card reports as a result."""

    def _preview(self, text):
        from apps.Imagi.Build.api.views import _message_preview
        return _message_preview(text)

    def test_reads_past_a_heading_line_to_the_substance(self):
        # A subagent's sign-off routinely opens with a header and puts what it
        # actually did underneath — stopping at line one would report nothing.
        preview = self._preview(
            "Here's what I built:\n\n"
            "- A pricing page with three tiers\n"
            "- A contact form that validates on submit\n"
        )
        self.assertIn('A pricing page with three tiers', preview)
        self.assertIn('A contact form', preview)

    def test_strips_markdown_chrome(self):
        preview = self._preview("## Done\n\n**Added** the `/contact` route.\n---\n")
        self.assertEqual(preview, 'Done Added the /contact route.')

    def test_caps_the_length(self):
        from apps.Imagi.Build.api.views import PREVIEW_LIMIT
        preview = self._preview('word ' * 400)
        self.assertLessEqual(len(preview), PREVIEW_LIMIT)

    def test_empty_message_previews_as_empty(self):
        self.assertEqual(self._preview(''), '')
        self.assertEqual(self._preview('\n\n---\n'), '')


class ConversationBriefTests(TestCase):
    """What a task was asked to do — the line its card shows while it runs."""

    def setUp(self):
        self.user = User.objects.create_user(username='briefs', password='pw123456')
        self.client.force_login(self.user)

    def _task(self, **kwargs):
        return AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra', project_id=1,
            kind='task', **kwargs
        )

    def _brief(self, conversation):
        resp = self.client.get(reverse('conversation_detail', args=[conversation.id]))
        self.assertEqual(resp.status_code, 200)
        return resp.json()['brief']

    def test_the_leads_goal_is_what_the_user_reads(self):
        # The whole point of the field: the brief may be an engineer's ticket
        # naming files, and the card must never show that when a goal exists.
        task = self._task(
            goal='Adding a contact page so customers can reach you.',
            queued_prompt='Create apps/contact/views/ContactView.vue with a form',
        )
        self.assertEqual(
            self._brief(task), 'Adding a contact page so customers can reach you.'
        )

    def test_brief_comes_from_the_queued_prompt_before_the_run_fires(self):
        task = self._task(queued_prompt='Add a contact page so customers can reach you.')
        self.assertEqual(
            self._brief(task), 'Add a contact page so customers can reach you.'
        )

    def test_brief_survives_the_run_that_clears_the_queued_prompt(self):
        # queued_prompt is cleared the moment the run starts, which is exactly
        # when the card needs the brief — so the opening message is the copy
        # that has to answer.
        task = self._task(queued_prompt='')
        AgentMessage.objects.create(
            conversation=task, role='user',
            content='Add a contact page so customers can reach you.',
        )
        AgentMessage.objects.create(
            conversation=task, role='assistant', content='Working on it.'
        )
        self.assertEqual(
            self._brief(task), 'Add a contact page so customers can reach you.'
        )

    def test_brief_is_trimmed_to_a_status_line(self):
        from apps.Imagi.Build.api.views import BRIEF_LIMIT
        task = self._task(queued_prompt='Goal: ' + 'x' * 400)
        self.assertLessEqual(len(self._brief(task)), BRIEF_LIMIT)

    def test_chat_threads_have_no_brief(self):
        # An ordinary thread's opening message is the user talking, which is
        # not a status line about anything.
        chat = AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra', project_id=1, kind='chat'
        )
        AgentMessage.objects.create(conversation=chat, role='user', content='hey')
        self.assertEqual(self._brief(chat), '')


class FailedTaskRunTests(TestCase):
    """A run that dies has to leave the task somewhere the user can act on.

    A background task nobody is watching must not be left at 'active' when its
    run raises: the Subagents pane and its dispatch card would go on reporting
    work in progress forever, its worktree would never be freed, and the only
    trace would be an error card in the main thread that cannot clear it.
    """

    def setUp(self):
        self.user = User.objects.create_user(username='failing', password='pw123456')
        self.service = ImagiAgentService()
        self.lead = AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra', project_id=1, kind='lead',
        )

    def _task(self, review_status='active'):
        return AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra', project_id=1, kind='task',
            parent=self.lead, review_status=review_status,
            worktree_path='/tmp/project--wt-1',
        )

    def _context(self):
        return AgentContext(
            user_id=self.user.id, project_id=1, conversation_kind='task',
        )

    def _stream(self, conversation, error):
        """Run process_stream with a stream that raises, and return its events."""
        class Exploding(_FakeStreamedRun):
            async def stream_events(self):
                yield _delta_event('I started ')
                raise error

        async def collect():
            return [
                event async for event in self.service.process_stream(
                    user_input='go', user=self.user, project_id=1,
                    conversation_id=conversation.id,
                )
            ]

        with patch.object(
            self.service, '_prepare_run',
            return_value=(conversation, self._context(), [{'role': 'user', 'content': 'go'}]),
        ), patch.object(
            type(self.service), 'agent', new_callable=PropertyMock
        ) as mock_agent, patch(
            'apps.Imagi.Build.services.base_agent.Runner'
        ) as mock_runner:
            mock_agent.return_value = SimpleNamespace()
            mock_runner.run_streamed.return_value = Exploding([])
            return async_to_sync(collect)()

    def test_streamed_failure_parks_the_task_and_queues_the_error(self):
        task = self._task()

        events = self._stream(task, RuntimeError('model exploded'))

        self.assertEqual(events[-1]['type'], 'error')
        task.refresh_from_db()
        # Not 'active': the run is over and nothing was merged.
        self.assertEqual(task.review_status, 'failed')
        # The worktree stays until the user dismisses the task — whatever the
        # run managed to write is still in it.
        self.assertNotEqual(task.worktree_path, '')
        check_in = AgentCheckIn.objects.get(conversation=task)
        self.assertEqual(check_in.kind, 'error')
        self.assertEqual(check_in.status, 'pending')
        self.assertEqual(check_in.lead_id, self.lead.id)
        self.assertIn('model exploded', check_in.body)

    def test_blocking_run_failure_parks_the_task(self):
        task = self._task()

        with patch.object(
            self.service, '_prepare_run',
            return_value=(task, self._context(), [{'role': 'user', 'content': 'go'}]),
        ), patch(
            'apps.Imagi.Build.services.base_agent.Runner.run_sync',
            side_effect=RuntimeError('worker died'),
        ):
            result = self.service.process(
                user_input='go', user=self.user, project_id=1,
                conversation_id=task.id,
            )

        self.assertFalse(result['success'])
        task.refresh_from_db()
        self.assertEqual(task.review_status, 'failed')
        self.assertIn('worker died', AgentCheckIn.objects.get(conversation=task).body)

    def test_a_failed_task_holds_one_queue_slot(self):
        task = self._task()

        self._stream(task, RuntimeError('first failure'))
        self._stream(task, RuntimeError('second failure'))

        pending = AgentCheckIn.objects.filter(conversation=task, status='pending')
        self.assertEqual(pending.count(), 1)
        self.assertIn('second failure', pending.first().body)

    def test_a_dropped_stream_parks_the_task(self):
        # The client went away mid-run — a reload, a closed tab, a dropped
        # connection. Nobody reports that ending, so the run's own cleanup
        # has to: left at 'active', the task read "starting" forever, with
        # no run behind it and nothing the user could do about it.
        task = self._task()

        class Unfinished(_FakeStreamedRun):
            async def stream_events(self):
                yield _delta_event('I started')
                yield _delta_event(' on the form')

        async def drop_after_first_words():
            stream = self.service.process_stream(
                user_input='go', user=self.user, project_id=1,
                conversation_id=task.id,
            )
            seen = []
            async for event in stream:
                seen.append(event['type'])
                if event['type'] == 'delta':
                    break
            # What the response does when the client is gone.
            await stream.aclose()
            return seen

        with patch.object(
            self.service, '_prepare_run',
            return_value=(task, self._context(), [{'role': 'user', 'content': 'go'}]),
        ), patch.object(
            type(self.service), 'agent', new_callable=PropertyMock
        ) as mock_agent, patch(
            'apps.Imagi.Build.services.base_agent.Runner'
        ) as mock_runner:
            mock_agent.return_value = SimpleNamespace()
            mock_runner.run_streamed.return_value = Unfinished([])
            seen = async_to_sync(drop_after_first_words)()

        self.assertEqual(seen, ['start', 'delta'])
        task.refresh_from_db()
        self.assertEqual(task.review_status, 'failed')
        self.assertIsNone(task.run_started_at)
        check_in = AgentCheckIn.objects.get(conversation=task)
        self.assertEqual(check_in.kind, 'error')
        self.assertEqual(check_in.status, 'pending')
        self.assertIn('cut off', check_in.body)
        # Whatever it managed to say before the cut is kept with it.
        self.assertEqual(
            [m.content for m in task.messages.filter(role='assistant')],
            ['I started'],
        )

    def test_a_run_that_finishes_is_not_parked(self):
        # The counterpart: a run that reaches its own ending has reported
        # itself, and the cleanup must not second-guess it.
        task = self._task()

        with patch.object(
            self.service, '_prepare_run',
            return_value=(task, self._context(), [{'role': 'user', 'content': 'go'}]),
        ), patch.object(
            type(self.service), 'agent', new_callable=PropertyMock
        ) as mock_agent, patch(
            'apps.Imagi.Build.services.base_agent.Runner'
        ) as mock_runner, patch.object(
            self.service, '_finalize_task_run'
        ) as finalize:
            mock_agent.return_value = SimpleNamespace()
            mock_runner.run_streamed.return_value = _FakeStreamedRun(
                [_delta_event('All done.')], final_output='All done.'
            )

            async def collect():
                return [
                    event async for event in self.service.process_stream(
                        user_input='go', user=self.user, project_id=1,
                        conversation_id=task.id,
                    )
                ]

            events = async_to_sync(collect)()

        self.assertEqual(events[-1]['type'], 'done')
        finalize.assert_called_once()
        self.assertFalse(AgentCheckIn.objects.filter(kind='error').exists())

    def test_accepted_work_is_never_relabelled_by_a_later_failure(self):
        # The task's changes are already in the app; calling it failed would
        # make the record lie about where that work went.
        task = self._task(review_status='accepted')

        self.service._park_failed_task(task, 'The task hit an error: boom')

        task.refresh_from_db()
        self.assertEqual(task.review_status, 'accepted')

    def test_canonical_threads_are_left_alone(self):
        # A chat/lead failure is reported to the user who is sitting there
        # watching it; there is no review lifecycle to park.
        chat = AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra', project_id=1, kind='chat',
        )

        self.service._park_failed_task(chat, 'The task hit an error: boom')

        chat.refresh_from_db()
        self.assertEqual(chat.review_status, '')
        self.assertEqual(AgentCheckIn.objects.count(), 0)


class TaskTurnCapTests(TestCase):
    """A background task's turn cap: continue the work, then ask the user.

    Nobody is watching a task thread, so reaching the cap there is a place to
    pick back up rather than a place to stop. Only a task still unfinished
    after its continuations reaches the user, and it arrives as a question in
    the main thread's queue — never as a task stranded mid-run.
    """

    def setUp(self):
        self.user = User.objects.create_user(username='capper', password='pw123456')
        self.service = ImagiAgentService()
        self.conversation = SimpleNamespace(id=11, kind='task')
        self.context = AgentContext(user_id=self.user.id, project_id=1)
        self.prompts = []
        self.parked = []

        def prepare(**kwargs):
            self.prompts.append(kwargs['user_input'])
            return (
                self.conversation,
                self.context,
                [{'role': 'user', 'content': kwargs['user_input']}],
            )

        self.service._prepare_run = prepare
        self.service.add_assistant_message = lambda conv, content, metadata=None: None
        self.service._finalize_task_run = lambda conv, ctx, content: None
        self.service._clear_run_started = lambda conv: None
        self.service._record_usage_event = lambda *a, **kw: None
        self.service.autoname_from_first_reply = lambda *a, **kw: ''
        self.service._continuation_allowed = lambda user: True
        self.service._park_capped_task = lambda cid: self.parked.append(cid)

    def _capping_run(self, text):
        class HitsTurnCap(_FakeStreamedRun):
            async def stream_events(inner):
                yield _delta_event(text)
                raise MaxTurnsExceeded('Max turns (60) exceeded')

        return HitsTurnCap([])

    async def _collect(self):
        return [
            event async for event in self.service.process_stream(
                user_input='add a contact page', user=self.user, project_id=1
            )
        ]

    def _run(self, runs):
        with patch.object(type(self.service), 'agent', new_callable=PropertyMock) as mock_agent, \
                patch('apps.Imagi.Build.services.base_agent.Runner') as mock_runner:
            mock_agent.return_value = SimpleNamespace()
            mock_runner.run_streamed.side_effect = runs
            self.mock_runner = mock_runner
            return async_to_sync(self._collect)()

    def test_capped_task_continues_itself_and_finishes(self):
        events = self._run([
            self._capping_run('Started the page '),
            _FakeStreamedRun([_delta_event('and finished it.')], final_output='Done.'),
        ])

        # The cap never reaches the client: the run simply kept going.
        self.assertNotIn('error', [e['type'] for e in events])
        self.assertEqual(events[-1]['type'], 'done')
        self.assertEqual(events[-1]['response'], 'Done.')
        # One run, as far as the user's thread is concerned.
        self.assertEqual([e['type'] for e in events].count('start'), 1)
        # The second round resumed the same conversation, unprompted.
        self.assertEqual(len(self.prompts), 2)
        self.assertNotEqual(self.prompts[1], self.prompts[0])
        self.assertEqual(self.parked, [])

    def test_task_asks_the_user_once_its_continuations_run_out(self):
        rounds = TASK_AUTO_CONTINUE_ROUNDS + 1
        events = self._run([self._capping_run('Still going ') for _ in range(rounds)])

        self.assertEqual(len(self.prompts), rounds)
        error = events[-1]
        self.assertEqual(error['type'], 'error')
        self.assertEqual(error['code'], 'max_turns')
        # Parked for the user rather than left mid-run.
        self.assertEqual(self.parked, [self.conversation.id])

    def test_a_spent_usage_allowance_stops_the_continuations(self):
        self.service._continuation_allowed = lambda user: False
        events = self._run([self._capping_run('One round only ')])

        # No second run: continuing would spend past a limit the user has hit.
        self.assertEqual(len(self.prompts), 1)
        self.assertEqual(events[-1]['code'], 'max_turns')
        self.assertEqual(self.parked, [self.conversation.id])

    def test_chat_run_reports_its_cap_immediately(self):
        # The user is sitting in front of a chat thread, so its cap is theirs
        # to see and act on — no silent continuation.
        self.conversation.kind = 'chat'
        events = self._run([self._capping_run('Thinking ')])

        self.assertEqual(len(self.prompts), 1)
        self.assertEqual(events[-1]['code'], 'max_turns')
        self.assertEqual(self.parked, [])

    def test_tasks_get_a_bigger_loop_than_chat(self):
        self.assertEqual(
            self.service._max_turns_for(SimpleNamespace(kind='task')), TASK_MAX_TURNS
        )
        self.assertEqual(
            self.service._max_turns_for(SimpleNamespace(kind='chat')), MAX_AGENT_TURNS
        )
        self.assertGreater(TASK_MAX_TURNS, MAX_AGENT_TURNS)


class ParkCappedTaskTests(TestCase):
    """A task out of continuations lands where the user can answer it."""

    def setUp(self):
        self.user = User.objects.create_user(username='parker', password='pw123456')
        self.service = ImagiAgentService()
        self.lead = AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra', project_id=1, kind='lead'
        )
        self.task = AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra', project_id=1, kind='task',
            parent=self.lead, review_status='active',
            goal='add a contact page so visitors can reach you',
            worktree_path='/tmp/project--wt-1',
        )

    def test_parking_queues_a_question_and_keeps_the_worktree(self):
        self.service._park_capped_task(self.task.id)
        self.task.refresh_from_db()

        self.assertEqual(self.task.review_status, 'input')
        # The worktree is what the user's answer resumes into: merging or
        # dropping it here would throw the unfinished work away.
        self.assertEqual(self.task.worktree_path, '/tmp/project--wt-1')
        check_in = AgentCheckIn.objects.get(conversation=self.task, status='pending')
        # A question, not an error: the card it renders takes an answer, and
        # the answer is what resumes the task.
        self.assertEqual(check_in.kind, 'question')
        self.assertIn('keep going', check_in.body)
        self.assertEqual(check_in.lead, self.lead)

    def test_parking_replaces_an_earlier_entry_from_the_same_task(self):
        # A task holds at most one live queue slot, so an earlier round's
        # entry must not sit alongside this one.
        AgentCheckIn.objects.create(
            user=self.user, project_id=1, conversation=self.task, lead=self.lead,
            kind='error', body='an earlier round',
        )
        self.service._park_capped_task(self.task.id)

        pending = AgentCheckIn.objects.filter(conversation=self.task, status='pending')
        self.assertEqual([c.kind for c in pending], ['question'])


class CheckInQueueOrderTests(TestCase):
    """Queue order: first in, first out, whatever came back."""

    def setUp(self):
        self.user = User.objects.create_user(username='queuer', password='pw123456')
        self.token = Token.objects.create(user=self.user)
        self.lead = AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra', project_id=1, kind='lead'
        )

    def _check_in(self, kind, minutes_ago):
        task = AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra', project_id=1, kind='task',
            parent=self.lead, review_status='active',
        )
        check_in = AgentCheckIn.objects.create(
            user=self.user, project_id=1, conversation=task, lead=self.lead,
            kind=kind, body=f'{kind} body',
        )
        # created_at is auto_now_add, so age is set after the fact.
        AgentCheckIn.objects.filter(id=check_in.id).update(
            created_at=timezone.now() - timedelta(minutes=minutes_ago)
        )
        return check_in

    def _queue(self):
        response = self.client.get(
            reverse('check_ins_list'),
            {'project_id': 1},
            HTTP_AUTHORIZATION=f'Token {self.token.key}',
        )
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_the_queue_is_the_order_things_came_back(self):
        # Several subagents working at once come back whenever they finish,
        # and the user works down the pile in that order. Nothing is ranked:
        # a queue that reshuffles itself as new items land is one the user
        # cannot predict, and every entry here is a decision either way.
        finished = self._check_in('ready', minutes_ago=30)
        failed = self._check_in('error', minutes_ago=20)
        question = self._check_in('question', minutes_ago=1)

        queue = self._queue()
        self.assertEqual(
            [c['id'] for c in queue], [finished.id, failed.id, question.id]
        )

    def test_a_burst_of_simultaneous_finishes_keeps_its_arrival_order(self):
        # Five subagents landing inside the same second share a created_at, so
        # ordering on the timestamp alone would let the queue shuffle between
        # polls. Arrival order is the tiebreak.
        filed = [self._check_in('question', minutes_ago=0) for _ in range(5)]

        self.assertEqual(
            [c['id'] for c in self._queue()], [c.id for c in filed]
        )


class StoppedAndStrandedTaskTests(TestCase):
    """A subagent that stops without finishing fails, whichever way it stopped.

    A dropped stream is parked by the run's own cleanup. These cover the two
    endings that have no cleanup at all: the workspace releasing the run (a
    stop, or a request that never got through), and a worker that died —
    which only the poll can notice, since nothing else is left to report it.
    Either way the task must not sit at 'active' reading "starting" forever;
    it fails, the queue says so, and the user can try it again.
    """

    def setUp(self):
        self.user = User.objects.create_user(username='stopper', password='pw123456')
        self.token = Token.objects.create(user=self.user)
        self.lead = AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra', project_id=1, kind='lead',
        )

    def _task(self, **fields):
        fields.setdefault('review_status', 'active')
        return AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra', project_id=1, kind='task',
            parent=self.lead, worktree_path='/tmp/project--wt-1', **fields,
        )

    def _age(self, task, minutes, marker='same'):
        """Backdate a task: updated_at is auto_now, so it is set after the fact.

        marker='same' backdates run_started_at with it (a worker that died
        mid-run, heartbeat and all); None clears it.
        """
        stamp = timezone.now() - timedelta(minutes=minutes)
        fields = {'updated_at': stamp}
        if marker == 'same':
            fields['run_started_at'] = stamp
        else:
            fields['run_started_at'] = marker
        AgentConversation.objects.filter(id=task.id).update(**fields)
        task.refresh_from_db()

    def _cancel(self, task, body=None):
        return self.client.post(
            reverse('conversation_cancel', args=[task.id]),
            data=json.dumps(body or {}), content_type='application/json',
            HTTP_AUTHORIZATION=f'Token {self.token.key}',
        )

    def _poll(self):
        response = self.client.get(
            reverse('check_ins_list'), {'project_id': 1},
            HTTP_AUTHORIZATION=f'Token {self.token.key}',
        )
        self.assertEqual(response.status_code, 200)
        return response.json()

    # --- the workspace releasing a run ---

    def test_stopping_a_running_task_fails_it(self):
        task = self._task(run_started_at=timezone.now())

        response = self._cancel(task)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['review_status'], 'failed')
        self.assertFalse(response.json()['is_running'])
        check_in = AgentCheckIn.objects.get(conversation=task)
        self.assertEqual(check_in.kind, 'error')
        self.assertIn('stopped before it finished', check_in.body)

    def test_the_client_can_say_why_the_run_ended(self):
        # A request that never reached the run has a better account of the
        # ending than a plain stop, and the queue card shows whichever it got.
        task = self._task(queued_prompt='Add a contact page.')

        self._cancel(task, {'reason': 'The request to start this subagent did not get through.'})

        task.refresh_from_db()
        self.assertEqual(task.review_status, 'failed')
        self.assertIn('did not get through', AgentCheckIn.objects.get(conversation=task).body)
        # The brief was never consumed, so it is still there for the retry.
        self.assertEqual(task.queued_prompt, 'Add a contact page.')

    def test_stopping_does_not_relabel_a_task_that_already_finished(self):
        # 'ready' and 'input' are runs that ended on their own terms; a
        # cancel from a stale tab must not turn them into failures.
        for review_status in ('ready', 'input', 'accepted', 'dismissed'):
            task = self._task(review_status=review_status, run_started_at=timezone.now())

            self._cancel(task)

            task.refresh_from_db()
            self.assertEqual(task.review_status, review_status)
            self.assertIsNone(task.run_started_at)
        self.assertEqual(AgentCheckIn.objects.count(), 0)

    def test_stopping_a_chat_only_releases_the_marker(self):
        chat = AgentConversation.objects.create(
            user=self.user, model_name='gpt-5.6-terra', project_id=1, kind='chat',
            run_started_at=timezone.now(),
        )

        response = self._cancel(chat)

        self.assertEqual(response.status_code, 200)
        chat.refresh_from_db()
        self.assertIsNone(chat.run_started_at)
        self.assertEqual(chat.review_status, '')
        self.assertEqual(AgentCheckIn.objects.count(), 0)

    # --- a worker that died ---

    def test_the_poll_fails_a_task_whose_worker_died(self):
        # Its heartbeat stopped long ago and nothing ever cleared it up.
        task = self._task()
        self._age(task, minutes=15)

        queue = self._poll()

        task.refresh_from_db()
        self.assertEqual(task.review_status, 'failed')
        self.assertEqual([c['kind'] for c in queue], ['error'])
        self.assertEqual(queue[0]['task']['id'], task.id)
        self.assertIn('stopped responding', queue[0]['body'])

    def test_the_poll_fails_a_task_left_active_with_no_run(self):
        # The marker was cleared but the status never moved on (a row from
        # before interrupted runs were parked, a cleanup that died halfway).
        task = self._task()
        self._age(task, minutes=5, marker=None)

        self._poll()

        task.refresh_from_db()
        self.assertEqual(task.review_status, 'failed')

    def test_the_workspace_opening_also_notices(self):
        # Reloading is the natural thing to do to a workspace that looks
        # stuck, so the list a reload fetches sweeps too.
        task = self._task()
        self._age(task, minutes=15)

        response = self.client.get(
            reverse('conversations_list_create'), {'project_id': 1},
            HTTP_AUTHORIZATION=f'Token {self.token.key}',
        )

        self.assertEqual(response.status_code, 200)
        listed = {c['id']: c for c in response.json()}
        self.assertEqual(listed[task.id]['review_status'], 'failed')

    def test_a_task_between_rounds_is_left_alone(self):
        # A turn-capped round clears the marker a moment before its
        # continuation sets it again: 'active', no run, but only just.
        task = self._task()
        self._age(task, minutes=1, marker=None)

        self._poll()

        task.refresh_from_db()
        self.assertEqual(task.review_status, 'active')

    def test_a_live_run_and_a_staged_dispatch_are_left_alone(self):
        running = self._task(run_started_at=timezone.now())
        # Dispatched but never fired: its brief is still staged, and the next
        # workspace to open starts it. Old, but not dead.
        staged = self._task(queued_prompt='Add a contact page.')
        self._age(staged, minutes=30, marker=None)

        self._poll()

        running.refresh_from_db()
        staged.refresh_from_db()
        self.assertEqual(running.review_status, 'active')
        self.assertEqual(staged.review_status, 'active')
        self.assertEqual(AgentCheckIn.objects.count(), 0)


class AskUserChoicesTests(TestCase):
    """ask_user can offer one-tap answers and a small sketch, for threads and
    the coordinator alike."""

    def _ask(self, **kwargs):
        """Call the real tool and return what it left on the run context."""
        from apps.Imagi.Build.services.tools import ask_user
        context = AgentContext(user_id=1, project_id=1, conversation_kind='task')
        args = {'question': 'Pickup or delivery?', **kwargs}
        output = async_to_sync(ask_user.on_invoke_tool)(
            SimpleNamespace(context=context, tool_name='ask_user', tool_call_id='t1'),
            json.dumps(args),
        )
        self.assertEqual(output, 'Pickup or delivery?')
        self.assertEqual(context.pending_question, 'Pickup or delivery?')
        return context.pending_question_details

    def test_keeps_two_to_four_short_distinct_options(self):
        details = self._ask(options=['Pickup only', '  Pickup  and delivery ', 'Pickup only', 'A', 'B', 'C'])
        self.assertEqual(details['options'], ['Pickup only', 'Pickup and delivery', 'A', 'B'])

    def test_drops_a_single_option(self):
        self.assertNotIn('options', self._ask(options=['Only one']))

    def test_keeps_an_svg_sketch_and_drops_anything_else(self):
        self.assertIn('visual', self._ask(visual='<svg viewBox="0 0 4 4"><rect/></svg>'))
        self.assertNotIn('visual', self._ask(visual='<img src=x onerror=alert(1)>'))
        self.assertNotIn('visual', self._ask(visual='<svg>' + 'x' * 20000 + '</svg>'))

    def test_the_question_and_its_choices_land_on_the_reply(self):
        from apps.Imagi.Build.services.base_agent import build_message_metadata, question_details
        context = AgentContext(user_id=1, project_id=1, conversation_kind='lead')
        self.assertIsNone(question_details(context))
        context.pending_question = 'Which page?'
        context.pending_question_details = {'options': ['Home', 'About']}
        metadata = build_message_metadata(question=question_details(context))
        self.assertEqual(metadata['question']['options'], ['Home', 'About'])

    def test_the_coordinator_can_ask_too(self):
        agent = create_coding_agent(kind='lead')
        self.assertIn('ask_user', [t.name for t in agent.tools])


class FirstBuildPageRunEndsAtItsWriteTests(SimpleTestCase):
    """A first-build page's run ends once its page is written and whole."""

    VIEW = 'frontend/vuejs/src/apps/home/views/OpeningHoursView.vue'

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.context = SimpleNamespace(context=SimpleNamespace(effective_project_path=self.root))

    def _decide(self, name, output, unresolved=()):
        from apps.Imagi.Build.services import coding_agent

        result = SimpleNamespace(tool=SimpleNamespace(name=name), output=json.dumps(output))
        with patch(
            'apps.Imagi.Build.services.frontend_integrity.find_unresolved_imports',
            return_value=list(unresolved),
        ):
            return coding_agent._finish_after_page_write(self.context, [result])

    def test_a_first_build_page_can_only_read_and_write_files(self):
        # Its brief carries what it needs; exploring tools only cost turns.
        from apps.Imagi.Build.services.coding_agent import create_coding_agent

        agent = create_coding_agent('claude-opus-5-6', kind='initial_build')
        self.assertEqual(
            {t.name for t in agent.tools},
            {'read_file', 'edit_file', 'update_file', 'create_file'},
        )

    def test_a_gpt_first_build_page_opens_with_its_write(self):
        # Reading the file its brief already holds was a whole Sol turn before
        # the home page; the SDK lifts the forced choice after that first call.
        from apps.Imagi.Build.services.coding_agent import create_coding_agent

        agent = create_coding_agent('gpt-6.2-sol', kind='initial_build')
        self.assertEqual(agent.model_settings.tool_choice, 'update_file')
        self.assertTrue(agent.reset_tool_choice)
        # Claude can't be forced to a tool while thinking, and other roles
        # choose their own tools.
        claude = create_coding_agent('claude-opus-5-6', kind='initial_build')
        self.assertIsNone(claude.model_settings.tool_choice)
        chat = create_coding_agent('gpt-6.2-sol', kind='chat')
        self.assertIsNone(chat.model_settings.tool_choice)

    def test_the_page_write_ends_the_run_without_a_summary_turn(self):
        decision = self._decide('update_file', {'success': True, 'path': self.VIEW})
        self.assertTrue(decision.is_final_output)
        self.assertEqual(decision.final_output, 'Your opening hours page is built.')

    def test_a_write_that_leaves_a_dangling_import_keeps_the_run_going(self):
        decision = self._decide(
            'update_file', {'success': True, 'path': self.VIEW},
            unresolved=[{'file': self.VIEW, 'import': './Missing.vue'}],
        )
        self.assertFalse(decision.is_final_output)

    def test_a_page_that_does_not_compile_keeps_the_run_going(self):
        decision = self._decide('update_file', {
            'success': True, 'path': self.VIEW, 'compile_errors': ['Invalid end tag. (line 4)'],
        })
        self.assertFalse(decision.is_final_output)

    def test_reads_failed_writes_and_other_files_keep_the_run_going(self):
        self.assertFalse(self._decide('read_file', {'success': True, 'path': self.VIEW}).is_final_output)
        self.assertFalse(self._decide('update_file', {'success': False, 'path': self.VIEW}).is_final_output)
        self.assertFalse(self._decide(
            'create_file', {'success': True, 'path': 'frontend/vuejs/src/apps/home/components/Hero.vue'}
        ).is_final_output)

    def test_only_the_first_build_ends_at_a_write(self):
        from apps.Imagi.Build.services import coding_agent

        agent = coding_agent.create_coding_agent('claude-opus-5-6', kind='initial_build')
        self.assertIs(agent.tool_use_behavior, coding_agent._finish_after_page_write)
        chat = coding_agent.create_coding_agent('claude-opus-5-6', kind='chat')
        self.assertIsNot(chat.tool_use_behavior, coding_agent._finish_after_page_write)
