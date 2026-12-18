"""
Model defaults: the models a person's new coordinators and threads start on.

Saved once for the account (Settings > Models, "Set new default"). A new
coordinator starts on the coordinator side and a newly dispatched thread on
the thread side; anything already running keeps what it has.
"""

import json
from types import SimpleNamespace

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from rest_framework.authtoken.models import Token

from apps.Imagi.Build.models import AgentConversation, ModelDefaults
from apps.Imagi.Build.services import model_defaults
from apps.Imagi.Build.services.tools import dispatch_task_impl, thread_defaults
from apps.Imagi.ProjectManager.models import Project as PMProject


@override_settings(OPENAI_KEY='test-openai-key')
class ModelDefaultsServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='defaultsvc', password='pw123456')

    def test_platform_defaults_until_something_is_saved(self):
        self.assertFalse(model_defaults.has_saved_defaults(self.user))
        self.assertEqual(model_defaults.defaults_for(self.user), {
            'coordinator': {'model': 'claude-opus-5-5', 'effort': 'medium', 'service_tier': ''},
            'thread': {'model': 'gpt-6-luna', 'effort': 'xhigh', 'service_tier': 'fast'},
        })

    def test_saving_both_sides(self):
        saved = model_defaults.save_defaults(self.user, {
            'coordinator': {'model': 'gpt-6-luna', 'effort': 'high', 'service_tier': 'fast'},
            'thread': {'model': 'claude-haiku-5-5', 'effort': 'low', 'service_tier': ''},
        })
        self.assertEqual(saved['coordinator'], {'model': 'gpt-6-luna', 'effort': 'high', 'service_tier': 'fast'})
        self.assertEqual(saved['thread'], {'model': 'claude-haiku-5-5', 'effort': 'low', 'service_tier': ''})
        self.assertEqual(ModelDefaults.objects.filter(user=self.user).count(), 1)

    def test_a_speed_the_model_lacks_is_saved_as_standard(self):
        saved = model_defaults.save_defaults(self.user, {
            'coordinator': {'model': 'claude-opus-5-5', 'effort': 'medium', 'service_tier': 'fast'},
            'thread': {'model': 'gpt-6-luna', 'effort': 'medium', 'service_tier': 'ultrafast'},
        })
        self.assertEqual(saved['coordinator']['service_tier'], '')
        self.assertEqual(saved['thread']['service_tier'], '')

    def test_max_is_capped_on_an_openai_model(self):
        saved = model_defaults.save_defaults(self.user, {
            'coordinator': {'model': 'gpt-6.2-sol', 'effort': 'max'},
            'thread': {'model': 'claude-opus-5-5', 'effort': 'max'},
        })
        self.assertEqual(saved['coordinator']['effort'], 'xhigh')
        self.assertEqual(saved['thread']['effort'], 'max')

    def test_unknown_values_are_refused(self):
        with self.assertRaises(model_defaults.InvalidDefaults):
            model_defaults.save_defaults(self.user, {'coordinator': {'model': 'gpt-2'}})
        with self.assertRaises(model_defaults.InvalidDefaults):
            model_defaults.save_defaults(self.user, {'thread': {'model': 'claude-opus-5-5', 'effort': 'turbo'}})
        self.assertFalse(model_defaults.has_saved_defaults(self.user))

    def test_a_retired_model_is_reseated(self):
        saved = model_defaults.save_defaults(self.user, {'thread': {'model': 'claude-fable-5-1', 'effort': 'high'}})
        self.assertEqual(saved['thread']['model'], 'claude-fable-5-2')


@override_settings(OPENAI_KEY='test-openai-key')
class NewThreadsUseTheDefaultsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='defaultthreads', password='pw123456')
        self.lead = AgentConversation.objects.create(
            user=self.user, model_name='claude-sonnet-5-5', project_id=None, kind='lead',
        )

    def _dispatch(self):
        ctx = SimpleNamespace(user_id=self.user.id, conversation_id=self.lead.id, dispatched_tasks=[])
        result = dispatch_task_impl(ctx, 'Add a contact page.', goal='A contact page')
        return AgentConversation.objects.get(id=result['dispatched_tasks'][0]['conversation_id'])

    def test_a_new_thread_starts_on_the_saved_thread_side(self):
        model_defaults.save_defaults(self.user, {
            'thread': {'model': 'gpt-6-luna', 'effort': 'high', 'service_tier': 'fast'},
        })
        thread = self._dispatch()
        self.assertEqual(thread.model_name, 'gpt-6-luna')
        self.assertEqual(thread.reasoning_effort, 'high')
        self.assertEqual(thread.service_tier, 'fast')

    def test_the_saved_defaults_win_over_old_per_project_settings(self):
        self.lead.thread_model_name = 'claude-haiku-5-5'
        self.lead.save()
        model_defaults.save_defaults(self.user, {'thread': {'model': 'claude-fable-5-2', 'effort': 'low'}})
        self.assertEqual(thread_defaults(self.lead), ('claude-fable-5-2', 'low'))

    def test_a_running_thread_is_left_alone(self):
        before = self._dispatch()
        model_defaults.save_defaults(self.user, {'thread': {'model': 'claude-haiku-5-5', 'effort': 'low'}})
        before.refresh_from_db()
        self.assertEqual(before.model_name, 'gpt-6-luna')
        self.assertEqual(before.service_tier, 'fast')

    def test_without_saved_defaults_threads_start_on_luna_fast_at_extra_high(self):
        thread = self._dispatch()
        self.assertEqual(thread.model_name, 'gpt-6-luna')
        self.assertEqual(thread.reasoning_effort, 'xhigh')
        self.assertEqual(thread.service_tier, 'fast')

    @override_settings(OPENAI_KEY='')
    def test_without_an_openai_key_threads_start_on_the_coordinator_model(self):
        thread = self._dispatch()
        self.assertEqual(thread.model_name, 'claude-opus-5-5')
        self.assertEqual(thread.reasoning_effort, 'medium')
        self.assertEqual(thread.service_tier, '')

    def test_an_older_per_project_thread_model_keeps_standard_speed(self):
        self.lead.thread_model_name = 'gpt-6.2-sol'
        self.lead.save()
        thread = self._dispatch()
        self.assertEqual(thread.model_name, 'gpt-6.2-sol')
        self.assertEqual(thread.reasoning_effort, 'medium')
        self.assertEqual(thread.service_tier, '')


@override_settings(OPENAI_KEY='test-openai-key')
class ModelDefaultsEndpointTests(TestCase):
    url = '/api/v1/agents/model-defaults/'

    def setUp(self):
        self.user = User.objects.create_user(username='defaultsapi', password='pw123456')
        token = Token.objects.create(user=self.user)
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {token.key}'

    def _put(self, body):
        return self.client.put(self.url, data=json.dumps(body), content_type='application/json')

    def test_get_reports_the_platform_defaults(self):
        data = self.client.get(self.url).json()
        self.assertFalse(data['saved'])
        self.assertEqual(data['coordinator']['model'], 'claude-opus-5-5')
        self.assertEqual(data['coordinator']['effort'], 'medium')
        self.assertEqual(data['thread'], {'model': 'gpt-6-luna', 'effort': 'xhigh', 'service_tier': 'fast'})

    def test_put_saves_and_get_reads_back(self):
        body = {
            'coordinator': {'model': 'gpt-6-luna', 'effort': 'medium', 'service_tier': 'fast'},
            'thread': {'model': 'claude-sonnet-5-5', 'effort': 'high', 'service_tier': ''},
        }
        response = self._put(body)
        self.assertEqual(response.status_code, 200, response.content)
        data = self.client.get(self.url).json()
        self.assertTrue(data['saved'])
        self.assertEqual(data['coordinator'], body['coordinator'])
        self.assertEqual(data['thread'], body['thread'])

    def test_bad_values_are_refused(self):
        self.assertEqual(self._put({'coordinator': {'model': 'nope'}}).status_code, 400)

    def test_signed_out_is_refused(self):
        self.client.defaults.pop('HTTP_AUTHORIZATION')
        self.assertIn(self.client.get(self.url).status_code, (401, 403))

    def test_a_new_coordinator_starts_on_the_coordinator_side(self):
        self._put({'coordinator': {'model': 'gpt-6-luna', 'effort': 'high', 'service_tier': 'fast'}})
        project = PMProject.objects.create(user=self.user, name='Defaults test')
        response = self.client.post(
            '/api/v1/agents/conversations/',
            data=json.dumps({'project_id': project.id, 'kind': 'lead', 'model_name': 'claude-opus-5-5'}),
            content_type='application/json',
        )
        self.assertIn(response.status_code, (200, 201), response.content)
        lead = AgentConversation.objects.get(id=response.json()['id'])
        self.assertEqual(lead.model_name, 'gpt-6-luna')
        self.assertEqual(lead.reasoning_effort, 'high')
        self.assertEqual(lead.service_tier, 'fast')
