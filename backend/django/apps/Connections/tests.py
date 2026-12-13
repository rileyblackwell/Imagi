"""AI accounts and connectors: each person sees and changes only their own."""

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import AIAccount

User = get_user_model()


class _SignedIn(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='me', password='pw123456!')
        self.other = User.objects.create_user(username='other', password='pw123456!')
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')


class AIAccountTests(_SignedIn):
    def test_requires_sign_in(self):
        self.client.credentials()
        resp = self.client.get(reverse('connections_api:ai-accounts'))
        self.assertEqual(resp.status_code, 401)

    def test_lists_chatgpt_and_gemini_not_claude(self):
        resp = self.client.get(reverse('connections_api:ai-accounts'))
        self.assertEqual(resp.status_code, 200)
        accounts = resp.json()['accounts']
        self.assertEqual([a['provider'] for a in accounts], ['openai', 'gemini'])
        self.assertEqual([a['name'] for a in accounts], ['ChatGPT', 'Gemini'])
        self.assertTrue(all(a['connected'] is False for a in accounts))
        self.assertTrue(all(a['available'] is False for a in accounts))

    @override_settings(CHATGPT_CONNECT_ENABLED=True)
    def test_available_follows_the_switch(self):
        accounts = self.client.get(reverse('connections_api:ai-accounts')).json()['accounts']
        self.assertEqual({a['provider']: a['available'] for a in accounts},
                         {'openai': True, 'gemini': False})

    def test_shows_only_your_own_connections(self):
        AIAccount.objects.create(user=self.other, provider='openai', account_email='o@example.com')
        AIAccount.objects.create(user=self.user, provider='gemini', account_email='me@example.com')
        accounts = self.client.get(reverse('connections_api:ai-accounts')).json()['accounts']
        by = {a['provider']: a for a in accounts}
        self.assertFalse(by['openai']['connected'])
        self.assertIsNone(by['openai']['account_email'])
        self.assertTrue(by['gemini']['connected'])
        self.assertEqual(by['gemini']['account_email'], 'me@example.com')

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

