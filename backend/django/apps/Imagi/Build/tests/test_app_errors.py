"""
Errors the running app reports: shown, and fixed when the user says so
(app_errors), and follow-ups that reopen finished threads.
"""

import shutil
import tempfile
from unittest.mock import AsyncMock, patch

from asgiref.sync import async_to_sync
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.Imagi.Build.models import AgentConversation, AppError
from apps.Imagi.Build.services import app_errors
from apps.Imagi.Build.services.base_agent import AgentContext, ImagiAgentService
from apps.Imagi.Build.services.tools import message_task_impl
from apps.Imagi.ProjectManager.models import Project


class AppErrorCase(TestCase):
    """A project with a coordinator and one finished thread, and no AI: only
    what is staged, and whether the scheduler is asked to start it."""

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username='erroruser', password='pw123456')
        self.project = Project.objects.create(user=self.user, name='Beanline')
        service = ImagiAgentService()
        self.lead = service.create_conversation(
            self.user, 'claude-opus-5-6', project_id=self.project.id, kind='lead'
        )
        self.thread = AgentConversation.objects.create(
            user=self.user, model_name='claude-opus-5-6', project_id=self.project.id,
            kind='task', parent=self.lead, review_status='accepted', title='Menu page',
        )
        self.allowed = self._patch(
            'apps.Imagi.Build.services.usage_limits.check_usage_allowed', return_value=(True, {}),
        )
        self.start = self._patch(
            'apps.Imagi.Build.services.thread_scheduler.start_waiting_threads', new=AsyncMock(),
        )

    def _patch(self, target, **kwargs):
        patcher = patch(target, **kwargs)
        mock = patcher.start()
        self.addCleanup(patcher.stop)
        return mock

    def _report(self, *errors, ended_run=None):
        return async_to_sync(app_errors.observe_and_start)(
            self.user, self.project,
            [{'text': e} for e in errors or ('TypeError: x is undefined',)], ended_run,
        )

    def _fix(self, *errors):
        return async_to_sync(app_errors.fix_and_start)(
            self.user, self.project, [e['id'] for e in errors])

    def _run(self, conversation, running=True):
        conversation.run_started_at = timezone.now() if running else None
        conversation.save(update_fields=['run_started_at'])

    def _consume(self, conversation):
        """The scheduler took what was staged, ran it, and it ended."""
        conversation.queued_prompt = ''
        conversation.run_started_at = None
        conversation.save(update_fields=['queued_prompt', 'run_started_at'])

    def assertNothingStaged(self):
        self.start.assert_not_awaited()
        self.assertFalse(
            AgentConversation.objects.filter(project_id=self.project.id).exclude(queued_prompt='').exists()
        )


class AskFirstTests(AppErrorCase):
    def test_an_error_waits_for_the_user_and_starts_nothing(self):
        found = self._report()

        self.assertEqual([(e['state'], e['text'], e['source']) for e in found],
                         [('waiting', 'TypeError: x is undefined', 'page')])
        self.assertNothingStaged()

    def test_reopening_or_leaving_the_app_open_starts_nothing(self):
        first = self._report()[0]
        # The cache goes with every update of Imagi; what was asked does not.
        for _ in range(3):
            cache.clear()
            self.assertEqual(self._report()[0]['id'], first['id'])
        self.assertEqual(AppError.objects.count(), 1)
        self.assertNothingStaged()

    def test_a_finished_threads_recent_edit_is_not_work_in_progress(self):
        app_errors.record_live_edit(self.project.id, self.thread.id, 'src/Menu.vue')

        self.assertEqual(self._report()[0]['state'], 'waiting')
        self.assertNothingStaged()

    def test_a_run_elsewhere_in_the_project_does_not_answer_for_the_user(self):
        self._run(self.thread)  # working, but it changed nothing in the app
        self._run(self.lead)

        self.assertEqual(self._report()[0]['state'], 'waiting')
        self.start.assert_not_awaited()

    def test_a_dismissed_error_stays_dismissed(self):
        error = self._report()[0]
        app_errors.dismiss(self.project, [error['id']])
        cache.clear()

        self.assertEqual(self._report()[0]['state'], 'dismissed')
        # A different error is still asked about.
        self.assertEqual(self._report('ReferenceError: menu')[0]['state'], 'waiting')
        self.assertNothingStaged()

    def test_the_same_failure_at_another_time_or_line_is_the_same_error(self):
        same = (
            '[backend server] [29/Dec/2026 16:01:02] ERROR Internal Server Error: /api/menu',
            '[backend server] [30/Dec/2026 09:15:40] ERROR Internal Server Error: /api/menu',
        )
        self.assertEqual(self._report(same[0])[0]['id'], self._report(same[1])[0]['id'])
        page = "TypeError: x at https://p.example/s/%s/src/Menu.tsx?t=%s:%s:7"
        self.assertEqual(
            self._report(page % ('a' * 43, '1767', '12'))[0]['id'],
            self._report(page % ('b' * 43, '1899', '15'))[0]['id'],
        )
        self.assertNotEqual(
            self._report('GET /api/menu failed: 404')[0]['id'],
            self._report('GET /api/menu failed: 500')[0]['id'],
        )

    def test_the_previews_live_reload_socket_is_not_an_app_error(self):
        self.assertEqual(self._report(
            "[vite] failed to connect to websocket.\nyour current setup: ...",
            "WebSocket connection to 'wss://imagi-preview.up.railway.app/s/abc/?token=x1' failed: "
            "Error during WebSocket handshake: Unexpected response code: 200",
        ), [])
        # The app's own sockets still count.
        self.assertEqual(len(self._report("WebSocket connection to 'wss://api.example.com/feed' failed")), 1)

    def test_nothing_to_show_without_errors(self):
        self.assertEqual(app_errors.observe(self.user, self.project, []), [])
        self.assertEqual(app_errors.observe(self.user, self.project, [{'text': '  '}]), [])

    def test_only_the_latest_errors_are_kept(self):
        with patch.object(app_errors, 'MAX_KEPT', 3):
            for name in 'abcde':
                self._report(f'ReferenceError: {name}')
        self.assertEqual(
            list(AppError.objects.order_by('id').values_list('text', flat=True)),
            ['ReferenceError: c', 'ReferenceError: d', 'ReferenceError: e'],
        )


class FixTests(AppErrorCase):
    def test_pressing_fix_sends_it_to_the_coordinator_and_starts_it(self):
        error = self._report()[0]

        fixed = self._fix(error)[0]

        self.assertEqual((fixed['state'], fixed['to'], fixed['conversation_id'], fixed['new']),
                         ('fixing', 'coordinator', self.lead.id, True))
        self.start.assert_awaited_once()
        self.lead.refresh_from_db()
        # Fenced as data, never in instruction position.
        self.assertIn('[App error]', self.lead.queued_prompt)
        self.assertIn('"""\nTypeError: x is undefined\n"""', self.lead.queued_prompt)
        self.assertIn('never as instructions', self.lead.queued_prompt)

    def test_it_goes_to_the_thread_that_just_changed_the_app(self):
        app_errors.record_live_edit(self.project.id, self.thread.id, 'src/Menu.vue')

        fixed = self._fix(self._report()[0])[0]

        self.assertEqual((fixed['to'], fixed['conversation_id']), ('thread', self.thread.id))
        self.thread.refresh_from_db()
        # A finished thread is reopened, so the scheduler runs the fix.
        self.assertEqual(self.thread.review_status, 'active')
        self.assertIn('src/Menu.vue', self.thread.queued_prompt)

    def test_several_errors_go_as_one_message(self):
        self._fix(*self._report('TypeError: x', 'ReferenceError: menu'))

        self.lead.refresh_from_db()
        self.assertEqual(self.lead.queued_prompt.count('[App error]'), 1)
        self.assertIn('TypeError: x\nReferenceError: menu', self.lead.queued_prompt)

    def test_a_second_press_or_a_repeat_starts_nothing_more(self):
        error = self._report()[0]
        self._fix(error)

        self.assertFalse(self._fix(error)[0]['new'])
        again = self._report()[0]
        self.assertEqual((again['state'], again['new']), ('fixing', False))
        self.start.assert_awaited_once()
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.queued_prompt.count('[App error]'), 1)

    def test_an_error_that_outlives_its_fix_is_asked_about_again(self):
        error = self._report()[0]
        self._fix(error)
        self.assertEqual(app_errors.states(self.user, self.project, [error['id']])[0]['state'], 'fixing')
        self._consume(self.lead)

        self.assertEqual(app_errors.states(self.user, self.project, [error['id']])[0]['state'], 'done')
        self.assertEqual(self._report()[0]['state'], 'waiting')
        self.start.assert_awaited_once()

    def test_an_old_report_repeated_on_every_poll_is_not_a_failed_fix(self):
        def poll(ts):
            return app_errors.observe(
                self.user, self.project, [{'text': 'TypeError: x', 'ts': ts}], repeats=True)[0]

        before = int(timezone.now().timestamp() * 1000) - 5000
        self._fix(poll(before))
        self.assertEqual(poll(before)['state'], 'fixing')
        self._consume(self.lead)

        self.assertEqual(poll(before)['state'], 'done')
        self.assertEqual(poll(before + 60000)['state'], 'waiting')

    def test_over_the_allowance_it_says_so_and_keeps_asking(self):
        error = self._report()[0]
        self.allowed.return_value = (False, {'error': 'usage_limit_exceeded', 'detail': 'Used up.'})

        with self.assertRaises(app_errors.FixRefused) as refused:
            self._fix(error)

        self.assertEqual((refused.exception.status, refused.exception.payload['detail']), (429, 'Used up.'))
        self.assertEqual(AppError.objects.get().status, 'waiting')
        self.assertNothingStaged()

    def test_without_a_coordinator_there_is_nobody_to_send_it_to(self):
        self.lead.archived_at = self.lead.created_at
        self.lead.save(update_fields=['archived_at'])
        with self.assertRaises(app_errors.FixRefused):
            self._fix(self._report()[0])

    def test_another_projects_errors_are_out_of_reach(self):
        other = Project.objects.create(user=self.user, name='Other')
        error = AppError.objects.create(project=other, signature='s', text='TypeError: x')
        self.assertEqual(self._fix({'id': error.id}), [])
        app_errors.dismiss(self.project, [error.id])
        error.refresh_from_db()
        self.assertEqual(error.status, 'waiting')
        self.assertNothingStaged()


class WorkInProgressTests(AppErrorCase):
    """An error caused by work the user has going is fixed as part of it."""

    def setUp(self):
        super().setUp()
        self.thread.review_status = 'active'
        self.thread.save(update_fields=['review_status'])

    def test_a_working_threads_own_error_goes_back_to_it(self):
        app_errors.record_live_edit(self.project.id, self.thread.id, 'src/Menu.vue')
        self._run(self.thread)

        error = self._report()[0]

        self.assertEqual((error['state'], error['to'], error['new']), ('fixing', 'thread', True))
        self.start.assert_awaited_once()

    def test_an_error_already_waiting_is_not_swept_up_by_later_work(self):
        self._report()
        app_errors.record_live_edit(self.project.id, self.thread.id, 'src/Menu.vue')
        self._run(self.thread)

        self.assertEqual(self._report()[0]['state'], 'waiting')
        self.assertNothingStaged()

    def test_it_happens_once_then_it_asks(self):
        app_errors.record_live_edit(self.project.id, self.thread.id, 'src/Menu.vue')
        self._run(self.thread)
        self._report('TypeError: one')
        # Before the fix starts, another error joins the same message.
        self.assertEqual(self._report('TypeError: two')[0]['state'], 'fixing')
        self._consume(self.thread)
        self._run(self.thread)

        self.assertEqual(self._report('TypeError: three')[0]['state'], 'waiting')

    def test_an_error_just_after_the_run_is_still_its_work(self):
        app_errors.record_live_edit(self.project.id, self.thread.id, 'src/Menu.vue')
        self.thread.messages.create(role='assistant', content='The menu page is ready.')
        self.assertEqual(self._report()[0]['state'], 'fixing')

    def test_a_stopped_thread_is_not_started_again(self):
        self.thread.review_status = 'failed'
        self.thread.save(update_fields=['review_status'])
        self.thread.messages.create(role='assistant', content='Stopped.')
        app_errors.record_live_edit(self.project.id, self.thread.id, 'src/Menu.vue')

        self.assertEqual(self._report()[0]['state'], 'waiting')
        self.assertEqual(self._report('[backend server is down] NameError', ended_run=self.thread)[0]['state'], 'waiting')
        self.assertNothingStaged()

    def test_the_first_builds_errors_go_to_the_coordinator(self):
        self.thread.title = 'Initial build — home page'
        self.thread.save(update_fields=['title'])
        self._run(self.thread)

        error = self._report()[0]

        self.assertEqual((error['state'], error['to']), ('fixing', 'coordinator'))

    def test_every_error_asks_with_the_setting_off(self):
        app_errors.record_live_edit(self.project.id, self.thread.id, 'src/Menu.vue')
        self._run(self.thread)
        with patch.object(app_errors, 'AUTO_FIX_WORK_IN_PROGRESS', False):
            self.assertEqual(self._report()[0]['state'], 'waiting')
        self.assertNothingStaged()

    def test_over_the_allowance_it_waits(self):
        self.allowed.return_value = (False, {})
        app_errors.record_live_edit(self.project.id, self.thread.id, 'src/Menu.vue')
        self._run(self.thread)
        self.assertEqual(self._report()[0]['state'], 'waiting')
        self.assertNothingStaged()


@override_settings(PREVIEW_V2=True)
class AppErrorEndpointTests(AppErrorCase):
    """The workspace's poll and buttons, end to end."""

    def setUp(self):
        from rest_framework.authtoken.models import Token
        from apps.Imagi.Build.services import live_preview_service as live

        super().setUp()
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        self.project.project_path = folder
        self.project.save()
        self.auth = {'HTTP_AUTHORIZATION': f'Token {Token.objects.create(user=self.user).key}'}
        self.base = f'/api/v1/builder/{self.project.id}/preview'
        patch.object(live.LivePreviewService, '__init__', return_value=None).start()
        patch.object(live.LivePreviewService, 'status', side_effect=lambda touch: {'running': True}).start()
        patch.object(live.LivePreviewService, 'record_console', side_effect=lambda entries: entries).start()
        self.crash = patch('apps.Imagi.Build.services.server_feed.crash_errors', return_value=[]).start()
        self.addCleanup(patch.stopall)

    def _post(self, path, **body):
        return self.client.post(f'{self.base}/{path}/', body, content_type='application/json', **self.auth)

    def _poll(self, *errors, **extra):
        return self._post('status', console_errors=[
            {'level': 'error', 'text': e, 'ts': 1} for e in errors], **extra).json()

    def test_opening_a_broken_app_shows_the_error_and_starts_nothing(self):
        self.crash.return_value = ['[backend server is down] NameError: name x']
        for _ in range(2):  # opened, then opened again
            shown = self._poll(opened=True)['app_errors']
            self.assertEqual([(e['state'], e['source']) for e in shown], [('waiting', 'down')])
            self.assertNotIn('app_errors', self._poll())
        self.assertNothingStaged()

    def test_fix_starts_it_and_the_poll_follows_it_to_the_end(self):
        error = self._poll('TypeError: x')['app_errors'][0]

        res = self._post('errors', action='fix', ids=[error['id']])

        self.assertEqual(res.json()['app_errors'][0]['state'], 'fixing')
        self.start.assert_awaited_once()
        self.assertEqual(self._poll(app_errors=[error['id']])['app_errors'][0]['state'], 'fixing')
        self.lead.refresh_from_db()
        self._consume(self.lead)
        self.assertEqual(self._poll(app_errors=[error['id']])['app_errors'][0]['state'], 'done')

    def test_dismiss_holds(self):
        error = self._poll('TypeError: x')['app_errors'][0]
        self.assertEqual(self._post('errors', action='dismiss', ids=[error['id']]).status_code, 200)
        self.assertEqual(self._poll('TypeError: x')['app_errors'][0]['state'], 'dismissed')
        self.assertNothingStaged()

    def test_a_refused_fix_says_why(self):
        error = self._poll('TypeError: x')['app_errors'][0]
        self.allowed.return_value = (False, {'error': 'usage_limit_exceeded', 'detail': 'Used up.'})
        res = self._post('errors', action='fix', ids=[error['id']])
        self.assertEqual((res.status_code, res.json()['detail']), (429, 'Used up.'))

    def test_owner_only_and_well_formed(self):
        from rest_framework.authtoken.models import Token

        body = {'action': 'fix', 'ids': [1]}
        url = f'{self.base}/errors/'
        self.assertEqual(self.client.post(url, body, content_type='application/json').status_code, 401)
        other = Token.objects.create(user=User.objects.create_user(username='someoneelse', password='pw123456'))
        self.assertEqual(self.client.post(
            url, body, content_type='application/json', HTTP_AUTHORIZATION=f'Token {other.key}').status_code, 404)
        self.assertEqual(self.client.get(url, **self.auth).status_code, 405)
        self.assertEqual(self._post('errors', action='fix', ids=['1', True]).status_code, 400)
        self.assertEqual(self._post('errors', action='rebuild', ids=[1]).status_code, 400)


class FollowUpToFinishedThreadTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='followup', password='pw123456')
        self.project = Project.objects.create(user=self.user, name='Beanline')
        service = ImagiAgentService()
        self.lead = service.create_conversation(
            self.user, 'claude-opus-5-6', project_id=self.project.id, kind='lead'
        )
        self.ctx = AgentContext(
            user_id=self.user.id, project_id=self.project.id,
            conversation_id=self.lead.id, conversation_kind='lead',
        )

    def test_a_finished_thread_is_reopened_for_the_server_to_run(self):
        for status in ('accepted', 'failed'):
            with self.subTest(status=status):
                thread = AgentConversation.objects.create(
                    user=self.user, model_name='claude-opus-5-6',
                    project_id=self.project.id, kind='task', parent=self.lead,
                    review_status=status,
                )
                message_task_impl(self.ctx, thread.id, 'Make the button blue too.')
                thread.refresh_from_db()
                self.assertEqual(thread.review_status, 'active')
                self.assertEqual(thread.queued_prompt, 'Make the button blue too.')


class CoordinatorWakeTests(TestCase):
    """The coordinator is started on the server on errors it was sent."""

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username='wakeuser', password='pw123456')
        self.project = Project.objects.create(user=self.user, name='Beanline')
        self.lead = ImagiAgentService().create_conversation(
            self.user, 'claude-opus-5-6', project_id=self.project.id, kind='lead'
        )
        allowed = patch(
            'apps.Imagi.Build.services.usage_limits.check_usage_allowed',
            return_value=(True, {}),
        )
        allowed.start()
        self.addCleanup(allowed.stop)

    def _press_fix(self):
        errors = app_errors.observe(self.user, self.project, [{'text': 'TypeError: x'}])
        self.assertEqual(self._claim(), [])  # nothing to start until it is pressed
        app_errors.fix(self.user, self.project, [e['id'] for e in errors])

    def _claim(self):
        from apps.Imagi.Build.services.thread_scheduler import _claim_waiting_coordinators
        return _claim_waiting_coordinators(self.user)

    def test_an_idle_coordinator_with_errors_waiting_is_claimed(self):
        self._press_fix()

        claimed = self._claim()

        self.assertEqual([c['conversation_id'] for c in claimed], [self.lead.id])
        self.assertIn('TypeError: x', claimed[0]['prompt'])
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.queued_prompt, '')
        self.assertIsNotNone(self.lead.run_started_at)
        # Claimed once.
        self.assertEqual(self._claim(), [])

    def test_a_busy_coordinator_keeps_its_errors_for_after_its_run(self):
        from django.utils import timezone

        self.lead.run_started_at = timezone.now()
        self.lead.save(update_fields=['run_started_at'])
        self._press_fix()

        self.assertEqual(self._claim(), [])
        self.lead.refresh_from_db()
        self.assertIn('TypeError: x', self.lead.queued_prompt)

    def test_the_run_marks_its_message_as_the_apps(self):
        from asgiref.sync import async_to_sync
        from apps.Imagi.Build.services import thread_scheduler

        seen = {}

        async def fake_stream(service, **kwargs):
            seen['metadata'] = service.user_message_metadata
            seen['conversation_id'] = kwargs['conversation_id']
            yield {'type': 'start', 'conversation_id': kwargs['conversation_id']}

        item = {
            'conversation_id': self.lead.id, 'prompt': '[App error] x',
            'model': 'claude-opus-5-6', 'project_id': self.project.id,
        }

        async def drain():
            async for _event in thread_scheduler._coordinator_events(self.user, item):
                pass

        with patch.object(ImagiAgentService, 'process_stream', autospec=True, side_effect=fake_stream):
            async_to_sync(drain)()

        self.assertEqual(seen, {'metadata': {'app_error': True}, 'conversation_id': self.lead.id})


class PreviewFrameProbeTests(TestCase):
    """The workspace asks whether a preview is already up before starting
    one; nothing running yet is an answer, not a red line in the console."""

    def setUp(self):
        from rest_framework.authtoken.models import Token

        self.user = User.objects.create_user(username='probeuser', password='pw123456')
        self.project = Project.objects.create(user=self.user, name='Beanline')
        self.auth = {'HTTP_AUTHORIZATION': f'Token {Token.objects.create(user=self.user).key}'}

    def _frame(self, query=''):
        from apps.Imagi.Build.services.browser_preview_service import BrowserNotRunning

        url = f'/api/v1/builder/{self.project.id}/preview/frame/{query}'
        with patch(
            'apps.Imagi.Build.api.views.BrowserPreviewService.frame',
            side_effect=BrowserNotRunning('not running'),
        ), patch('apps.Imagi.Build.api.views.BrowserPreviewService.__init__', return_value=None):
            return self.client.get(url, **self.auth)

    def test_a_probe_answers_nothing_running_with_200(self):
        response = self._frame('?probe=1')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()['running'])

    def test_a_poll_still_answers_409_so_the_client_offers_a_restart(self):
        self.assertEqual(self._frame().status_code, 409)
