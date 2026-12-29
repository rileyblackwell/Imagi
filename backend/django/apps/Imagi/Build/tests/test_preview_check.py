"""check_preview, server_logs and the dev-server feed: how a thread proves its
work, and how the coordinator knows the app is healthy."""

import asyncio
import json
import os
import tempfile
from unittest.mock import AsyncMock, patch

from agents import RunContextWrapper, ToolOutputImage
from agents.tool_context import ToolContext
from asgiref.sync import async_to_sync
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase

from apps.Imagi.Build.models import AgentConversation
from apps.Imagi.Build.services import app_errors, live_apply, preview_check, server_feed
from apps.Imagi.Build.services.base_agent import AgentContext
from apps.Imagi.Build.services.coding_agent import create_coding_agent
from apps.Imagi.ProjectManager.models import Project


def _call(ctx, **args):
    raw = json.dumps(args)
    return json.loads(asyncio.run(preview_check.check_preview.on_invoke_tool(
        ToolContext(context=ctx, tool_name='check_preview', tool_call_id='1', tool_arguments=raw), raw,
    )))


class CheckPreviewToolTests(SimpleTestCase):
    def _ctx(self, **extra):
        return AgentContext(user_id=1, project_id=1, conversation_kind='task', project_path='/app',
                            effective_project_path='/work', live_apply=True, **extra)

    def test_every_thread_has_it_whatever_model_it_runs_on(self):
        for model in ('gpt-6-luna', 'claude-opus-5-6'):
            names = {t.name for t in create_coding_agent(model, kind='task').tools}
            self.assertTrue({'check_preview', 'server_logs', 'check_backend'} <= names, names)
        lead = {t.name for t in create_coding_agent(kind='lead').tools}
        self.assertIn('server_logs', lead)
        self.assertNotIn('check_preview', lead)

    def test_the_tester_runs_on_luna_and_falls_back_to_haiku_without_a_key(self):
        with patch.object(preview_check, 'read_api_key', return_value='k'):
            self.assertEqual(preview_check.check_model(), 'gpt-6-luna')
        with patch.object(preview_check, 'read_api_key', return_value=None):
            self.assertEqual(preview_check.check_model(), 'claude-haiku-5-5')
        self.assertIn('screenshot', {t.name for t in preview_check.check_agent('gpt-6-luna').tools})
        self.assertIn('browser', {t.name for t in preview_check.check_agent('claude-haiku-5-5').tools})

    def test_a_report_comes_back_and_a_run_has_only_so_many(self):
        ctx = self._ctx()
        ctx.live_held_back['a.tsx'] = None
        report = {'success': True, 'passed': False, 'report': 'FAIL'}
        with patch.object(preview_check, 'run_check', AsyncMock(side_effect=lambda *a: dict(report))):
            for _ in range(preview_check.MAX_CHECKS_PER_RUN):
                result = _call(ctx, what_to_check='The menu opens')
                self.assertFalse(result['passed'])
                self.assertIn('a.tsx', result['note'])
            self.assertFalse(_call(ctx, what_to_check='The menu opens')['success'])

    def test_a_draft_is_not_in_the_app_so_it_cannot_be_checked_there(self):
        ctx = self._ctx()
        ctx.live_apply = False
        self.assertIn('until the user picks it', _call(ctx, what_to_check='x')['error'])

    def test_a_screenshot_reaches_the_tester_as_an_image(self):
        shot = [{'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/jpeg', 'data': 'QUJD'}}]
        with patch('apps.Imagi.Build.services.preview_browser_tool.PreviewBrowserToolset.run_member',
                   return_value=(shot, False)):
            result = preview_check._toolset(RunContextWrapper(self._ctx()), 'screenshot', {})
        self.assertIsInstance(result, ToolOutputImage)
        self.assertEqual(result.image_url, 'data:image/jpeg;base64,QUJD')

    def test_the_owner_s_own_checks_reach_the_tester_and_the_thread(self):
        ctx = self._ctx(project_checks='Prices in dollars')
        self.assertIn('Prices in dollars', preview_check._brief(ctx, 'The menu', '/'))
        agent = create_coding_agent(kind='task')
        self.assertIn('Prices in dollars', agent.instructions(RunContextWrapper(ctx), agent))


class ServerFeedTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username='feed', password='pw123456')
        self.dir = tempfile.mkdtemp()
        self.project = Project.objects.create(
            user=self.user, name='P', project_path=self.dir, is_active=True)
        self.lead = AgentConversation.objects.create(
            user=self.user, project_id=self.project.id, kind='lead', model_name='claude-opus-5-6')
        self.thread = AgentConversation.objects.create(
            user=self.user, project_id=self.project.id, kind='task', parent=self.lead,
            model_name='gpt-6-luna', review_status='accepted')
        self.service = server_feed._service(self.project)
        for path in (self.service.servers.backend_log_file, self.service.servers.frontend_log_file):
            self.addCleanup(lambda p=path: os.path.exists(p) and os.remove(p))
        self._log('VITE ready in 200 ms\n', 'frontend')

    def _log(self, text, name='backend'):
        servers = self.service.servers
        with open(servers.backend_log_file if name == 'backend' else servers.frontend_log_file, 'w') as f:
            f.write(text)

    def _states(self, backend='ready', frontend='ready'):
        return patch.object(server_feed, 'states',
                            return_value={'frontend': frontend, 'backend': backend})

    def test_the_coordinator_is_told_how_the_servers_are_doing(self):
        with self._states(backend='crashed'):
            line = server_feed.summary(self.project)
        self.assertIn('frontend running, backend down after an error', line)
        self.assertIn("aren't running", server_feed.summary(self.project))

    def test_the_log_tool_shows_the_latest_lines(self):
        self._log('one\n\x1b[31mtwo\x1b[0m\nthree\n')
        with self._states():
            report = server_feed.report(self.project, 'backend', 2)
        self.assertEqual(report, {'backend': {'state': 'running', 'log': 'two\nthree'}})

    CRASH = 'Traceback (most recent call last):\n  File "shop/views.py", line 3\nNameError: name x\n'

    def test_a_server_already_down_at_the_first_look_is_reported(self):
        self._log(self.CRASH)
        with self._states(backend='crashed'):
            errors = app_errors.new_server_log_errors(self.project)
        self.assertEqual(len(errors), 1)
        self.assertIn('views.py', errors[0])
        # Healthy servers' old log lines are not news.
        cache.clear()
        with self._states():
            self.assertEqual(app_errors.new_server_log_errors(self.project), [])

    def test_a_server_still_down_is_reported_again_when_the_app_is_opened(self):
        self._log(self.CRASH)
        with self._states(backend='crashed'):
            app_errors.new_server_log_errors(self.project)
            self.assertEqual(app_errors.new_server_log_errors(self.project), [])
            self.assertEqual(len(app_errors.new_server_log_errors(self.project, opened=True)), 1)

    def test_one_failure_in_the_log_is_one_error(self):
        self._log('ready\n')
        with self._states():
            app_errors.new_server_log_errors(self.project)
            self._log('ready\nInternal Server Error: /api/menu\nTraceback (most recent call last):\nNameError: name x\n')
            errors = app_errors.new_server_log_errors(self.project)
        self.assertEqual(len(errors), 1)
        self.assertIn('NameError', errors[0])

    def test_a_restarted_server_s_new_log_is_read_from_its_start(self):
        self._log('x' * 500)
        with self._states():
            app_errors.new_server_log_errors(self.project)
            self._log(self.CRASH)
            self.assertTrue(app_errors.new_server_log_errors(self.project))

    def test_a_run_that_leaves_a_server_down_reaches_an_agent_with_nobody_watching(self):
        self._log(self.CRASH)
        started = AsyncMock()
        with patch('apps.Imagi.Build.services.usage_limits.check_usage_allowed', return_value=(True, None)), \
                patch('apps.Imagi.Build.services.thread_scheduler.start_waiting_threads', started):
            with self._states():
                async_to_sync(app_errors.report_crash_after_run)(self.user, self.thread.id)
            started.assert_not_awaited()
            with self._states(backend='crashed'):
                async_to_sync(app_errors.report_crash_after_run)(self.user, self.thread.id)
        started.assert_awaited_once()
        self.lead.refresh_from_db()
        self.assertIn('NameError', self.lead.queued_prompt)
