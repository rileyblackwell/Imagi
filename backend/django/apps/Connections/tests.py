"""AI accounts and connectors: each person sees and changes only their own."""

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import AIAccount

User = get_user_model()


class _SignedIn(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username='me', password='pw123456!')
        self.other = User.objects.create_user(username='other', password='pw123456!')
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')


class AIAccountTests(_SignedIn):
    def test_requires_sign_in(self):
        self.client.credentials()
        resp = self.client.get(reverse('connections_api:ai-accounts'))
        self.assertEqual(resp.status_code, 401)

    def test_lists_chatgpt_only_for_now(self):
        # Gemini comes after ChatGPT works; Claude isn't allowed.
        resp = self.client.get(reverse('connections_api:ai-accounts'))
        self.assertEqual(resp.status_code, 200)
        accounts = resp.json()['accounts']
        self.assertEqual([a['provider'] for a in accounts], ['openai'])
        self.assertEqual(accounts[0]['name'], 'ChatGPT')
        self.assertIs(accounts[0]['connected'], False)
        self.assertIs(accounts[0]['available'], False)
        self.assertIs(accounts[0]['plan_enabled'], False)

    @override_settings(CHATGPT_CONNECT_ENABLED=True, OPENAI_CLIENT_ID='oaiapp_x')
    def test_available_follows_the_switch_and_client(self):
        accounts = self.client.get(reverse('connections_api:ai-accounts')).json()['accounts']
        self.assertTrue(accounts[0]['available'])

    def test_shows_only_your_own_connections(self):
        AIAccount.objects.create(user=self.other, provider='openai', account_email='o@example.com')
        accounts = self.client.get(reverse('connections_api:ai-accounts')).json()['accounts']
        self.assertFalse(accounts[0]['connected'])
        self.assertIsNone(accounts[0]['account_email'])
        AIAccount.objects.create(user=self.user, provider='openai', account_email='me@example.com')
        accounts = self.client.get(reverse('connections_api:ai-accounts')).json()['accounts']
        self.assertTrue(accounts[0]['connected'])
        self.assertEqual(accounts[0]['account_email'], 'me@example.com')

    def test_connect_says_not_set_up_yet(self):
        resp = self.client.post(reverse('connections_api:ai-account-connect', args=['openai']))
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.json()['detail'], "Connecting ChatGPT isn't set up yet.")

    def test_unknown_provider_is_not_found(self):
        for name, method in (('ai-account-connect', 'post'), ('ai-account-disconnect', 'delete')):
            resp = getattr(self.client, method)(reverse(f'connections_api:{name}', args=['claude']))
            self.assertEqual(resp.status_code, 404)

    def test_disconnect_removes_only_your_own(self):
        AIAccount.objects.create(user=self.other, provider='openai')
        AIAccount.objects.create(user=self.user, provider='openai')
        resp = self.client.delete(reverse('connections_api:ai-account-disconnect', args=['openai']))
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(AIAccount.objects.filter(user=self.user).exists())
        self.assertTrue(AIAccount.objects.filter(user=self.other, provider='openai').exists())


class ConnectorTests(_SignedIn):
    def _add(self, **body):
        data = {'name': 'Stripe', 'url': 'https://mcp.stripe.com'}
        data.update(body)
        return self.client.post(reverse('connections_api:connectors'), data, format='json')

    def test_add_list_and_remove(self):
        resp = self._add()
        self.assertEqual(resp.status_code, 201)
        cid = resp.json()['id']
        rows = self.client.get(reverse('connections_api:connectors')).json()['connectors']
        self.assertEqual([(r['name'], r['url']) for r in rows], [('Stripe', 'https://mcp.stripe.com')])
        resp = self.client.delete(reverse('connections_api:connector-detail', args=[cid]))
        self.assertEqual(resp.status_code, 204)
        self.assertEqual(self.client.get(reverse('connections_api:connectors')).json()['connectors'], [])

    def test_requires_https_and_a_name(self):
        for body, field in (({'url': 'http://example.com'}, 'url'),
                            ({'url': 'not a url'}, 'url'),
                            ({'url': 'https://user:pw@example.com'}, 'url'),
                            ({'name': '   '}, 'name')):
            with self.subTest(body=body):
                resp = self._add(**body)
                self.assertEqual(resp.status_code, 400)
                self.assertIn(field, resp.json())

    def test_no_duplicates_and_a_cap(self):
        self.assertEqual(self._add().status_code, 201)
        self.assertEqual(self._add().status_code, 400)
        from .models import Connector
        for i in range(Connector.MAX_PER_USER - 1):
            Connector.objects.create(user=self.user, name=f'C{i}', url=f'https://c{i}.example.com')
        resp = self._add(url='https://one-more.example.com')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('detail', resp.json())

    def test_isolated_per_user(self):
        from .models import Connector
        theirs = Connector.objects.create(user=self.other, name='Theirs', url='https://theirs.example.com')
        self.assertEqual(self.client.get(reverse('connections_api:connectors')).json()['connectors'], [])
        resp = self.client.delete(reverse('connections_api:connector-detail', args=[theirs.pk]))
        self.assertEqual(resp.status_code, 404)
        self.assertTrue(Connector.objects.filter(pk=theirs.pk).exists())
        # Someone else having the same address doesn't block you.
        self.assertEqual(self._add(url='https://theirs.example.com').status_code, 201)


class PlanLimitTests(_SignedIn):
    """A connected plan's "usage limit reached" refusal, kept for the pop-up."""

    def test_recognises_the_code_on_the_error_or_its_cause(self):
        from .plan_limits import is_plan_limit_error

        class APIError(Exception):
            def __init__(self, body):
                super().__init__('Error code: 429')
                self.body = body

        direct = APIError({'error': {'code': 'subscription_sharing_usage_limit_exceeded'}})
        self.assertTrue(is_plan_limit_error(direct))
        try:
            try:
                raise direct
            except APIError as inner:
                raise RuntimeError('model call failed') from inner
        except RuntimeError as wrapped:
            self.assertTrue(is_plan_limit_error(wrapped))
        mid_stream = RuntimeError('response.failed: subscription_sharing_usage_limit_exceeded')
        self.assertTrue(is_plan_limit_error(mid_stream))
        self.assertFalse(is_plan_limit_error(APIError({'error': {'code': 'rate_limit_exceeded'}})))

    def test_marks_only_the_callers_own_connection(self):
        from .plan_limits import mark_plan_limit_reached

        mine = AIAccount.objects.create(user=self.user, provider='openai')
        theirs = AIAccount.objects.create(user=self.other, provider='openai')
        mark_plan_limit_reached(self.user, 'openai')
        mine.refresh_from_db()
        theirs.refresh_from_db()
        self.assertIsNotNone(mine.plan_limit_reached_at)
        self.assertIsNone(theirs.plan_limit_reached_at)

    def test_no_connection_or_no_plan_is_a_no_op(self):
        from .plan_limits import mark_plan_limit_reached

        mark_plan_limit_reached(self.user, 'openai')
        mark_plan_limit_reached(self.user, 'anthropic')
        mark_plan_limit_reached(None, 'openai')
        self.assertFalse(AIAccount.objects.exists())
