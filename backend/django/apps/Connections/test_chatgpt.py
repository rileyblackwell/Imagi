"""Sign in with ChatGPT: the connect flow, token storage and isolation.

OpenAI is never called: the token endpoint is mocked and ID tokens are signed
with a key made for the test.
"""

import time
from datetime import timedelta
from unittest import mock
from urllib.parse import parse_qs, urlparse

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from . import chatgpt, crypto
from .api.views import CONNECT_COOKIE
from .models import AIAccount, PendingAIConnection

User = get_user_model()
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
CLIENT = 'oaiapp_test'
ON = dict(
    CHATGPT_CONNECT_ENABLED=True,
    OPENAI_CLIENT_ID=CLIENT,
    OPENAI_CLIENT_SECRET='',
    FRONTEND_URL='https://imagi.example',
    CHATGPT_REDIRECT_URI='',
    CHATGPT_SCOPES='',
)


def id_token(nonce, **overrides):
    claims = {
        'iss': chatgpt.ISSUER,
        'aud': CLIENT,
        'sub': 'user-abc',
        'email': 'me@chatgpt.example',
        'iat': int(time.time()),
        'exp': int(time.time()) + 600,
        'nonce': nonce,
    }
    claims.update(overrides)
    return jwt.encode(claims, KEY, algorithm='RS256')


def token_response(payload, status=200):
    resp = mock.Mock(status_code=status)
    resp.json.return_value = payload
    return resp


@override_settings(**ON)
@mock.patch.object(chatgpt, '_signing_key', lambda _token: KEY.public_key())
class ChatGPTConnectTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username='me', password='pw123456!', email='me@example.com')
        self.other = User.objects.create_user(username='other', password='pw123456!')
        self.token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')

    def start(self, next_path='/imagi/connect'):
        resp = self.client.post(
            reverse('connections_api:ai-account-connect', args=['openai']),
            {'next': next_path},
            format='json',
        )
        self.assertEqual(resp.status_code, 200)
        url = resp.json()['authorize_url']
        params = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
        return resp, url, params

    def callback(self, params, **query):
        self.client.credentials()  # OpenAI's redirect carries no Imagi token
        return self.client.get(reverse('connections_api:chatgpt-callback'), {**params, **query})

    def test_connect_answers_with_openais_sign_in_address(self):
        resp, url, params = self.start()
        self.assertTrue(url.startswith(chatgpt.AUTHORIZE_URL + '?'))
        self.assertEqual(params['client_id'], CLIENT)
        self.assertEqual(params['response_type'], 'code')
        self.assertEqual(params['redirect_uri'], 'https://imagi.example/api/v1/auth/ai-accounts/openai/callback/')
        self.assertEqual(params['code_challenge_method'], 'S256')
        self.assertIn('chatgpt.tokens.use.direct', params['scope'].split())
        self.assertEqual(params['resource'], 'https://api.openai.com/v1')
        cookie = resp.cookies[CONNECT_COOKIE]
        self.assertTrue(cookie['httponly'])
        self.assertEqual(cookie['samesite'], 'Lax')
        pending = PendingAIConnection.objects.get(user=self.user)
        self.assertEqual(pending.state_hash, chatgpt.hash_value(params['state']))
        self.assertNotIn(params['state'], pending.state_hash)

    def _complete(self, scope='openid profile email offline_access resource.invoke chatgpt.tokens.use.direct', next_path='/imagi/connect'):
        _resp, _url, params = self.start(next_path)
        tokens = {
            'access_token': 'access-1',
            'refresh_token': 'refresh-1',
            'expires_in': 3600,
            'scope': scope,
            'id_token': id_token(params['nonce']),
        }
        with mock.patch.object(chatgpt.requests, 'post', return_value=token_response(tokens)) as post:
            resp = self.callback({'state': params['state'], 'code': 'the-code'})
        return resp, post, params

    def test_full_connect_stores_encrypted_tokens_and_goes_on_to_projects(self):
        resp, post, params = self._complete()
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp['Location'], 'https://imagi.example/imagi/projects?chatgpt=connected')
        sent = post.call_args.kwargs['data']
        self.assertEqual(sent['grant_type'], 'authorization_code')
        self.assertEqual(sent['code'], 'the-code')
        import base64, hashlib
        challenge = base64.urlsafe_b64encode(hashlib.sha256(sent['code_verifier'].encode()).digest()).rstrip(b'=').decode()
        self.assertEqual(challenge, params['code_challenge'])
        account = AIAccount.objects.get(user=self.user, provider='openai')
        self.assertTrue(account.plan_enabled)
        self.assertEqual(account.account_email, 'me@chatgpt.example')
        self.assertEqual(account.subject, 'user-abc')
        self.assertNotIn('access-1', account.access_token_encrypted)
        self.assertEqual(crypto.decrypt(account.access_token_encrypted), 'access-1')
        self.assertEqual(crypto.decrypt(account.refresh_token_encrypted), 'refresh-1')
        self.assertFalse(PendingAIConnection.objects.exists())

    def test_list_shows_connected_without_tokens(self):
        self._complete()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        accounts = self.client.get(reverse('connections_api:ai-accounts')).json()['accounts']
        self.assertEqual([a['provider'] for a in accounts], ['openai'])
        self.assertTrue(accounts[0]['connected'])
        self.assertTrue(accounts[0]['plan_enabled'])
        self.assertNotIn('access-1', str(accounts))

    def test_from_settings_goes_back_to_settings(self):
        resp, _post, _params = self._complete(next_path='/settings/ai-accounts')
        self.assertEqual(resp['Location'], 'https://imagi.example/settings/ai-accounts?chatgpt=connected')

    def test_signing_in_without_plan_use_is_marked(self):
        resp, _post, _params = self._complete(scope='openid profile email offline_access')
        self.assertIn('plan=off', resp['Location'])
        self.assertFalse(AIAccount.objects.get(user=self.user).plan_enabled)
        self.assertIsNone(chatgpt.access_token_for(self.user))

    def test_state_is_single_use(self):
        _resp, _post, params = self._complete()
        resp = self.callback({'state': params['state'], 'code': 'again'})
        self.assertIn('reason=expired', resp['Location'])

    def test_a_link_from_another_browser_is_refused(self):
        _resp, _url, params = self.start()
        self.client.cookies.pop(CONNECT_COOKIE)
        with mock.patch.object(chatgpt.requests, 'post') as post:
            resp = self.callback({'state': params['state'], 'code': 'c'})
        self.assertIn('reason=other_browser', resp['Location'])
        post.assert_not_called()
        self.assertFalse(AIAccount.objects.exists())

    def test_unknown_state_is_refused(self):
        with mock.patch.object(chatgpt.requests, 'post') as post:
            resp = self.callback({'state': 'made-up', 'code': 'c'})
        self.assertIn('reason=expired', resp['Location'])
        post.assert_not_called()

    def test_an_old_attempt_is_refused(self):
        _resp, _url, params = self.start()
        PendingAIConnection.objects.update(created_at=timezone.now() - timedelta(minutes=11))
        resp = self.callback({'state': params['state'], 'code': 'c'})
        self.assertIn('reason=expired', resp['Location'])

    def test_declining_on_openai_says_so(self):
        _resp, _url, params = self.start()
        resp = self.callback({'state': params['state'], 'error': 'access_denied'})
        self.assertEqual(resp['Location'], 'https://imagi.example/imagi/connect?chatgpt=error&reason=declined')

    def test_a_wrong_nonce_is_refused(self):
        _resp, _url, params = self.start()
        tokens = {'access_token': 'a', 'id_token': id_token('wrong'), 'scope': 'openid'}
        with mock.patch.object(chatgpt.requests, 'post', return_value=token_response(tokens)):
            resp = self.callback({'state': params['state'], 'code': 'c'})
        self.assertIn('reason=failed', resp['Location'])
        self.assertFalse(AIAccount.objects.exists())

    def test_a_token_for_another_app_is_refused(self):
        _resp, _url, params = self.start()
        tokens = {'access_token': 'a', 'id_token': id_token(params['nonce'], aud='oaiapp_other'), 'scope': 'openid'}
        with mock.patch.object(chatgpt.requests, 'post', return_value=token_response(tokens)):
            resp = self.callback({'state': params['state'], 'code': 'c'})
        self.assertIn('reason=failed', resp['Location'])

    def test_token_endpoint_error_is_reported_plainly(self):
        _resp, _url, params = self.start()
        with mock.patch.object(chatgpt.requests, 'post', return_value=token_response({'error': 'invalid_grant'}, 400)):
            resp = self.callback({'state': params['state'], 'code': 'c'})
        self.assertIn('reason=failed', resp['Location'])

    def test_confidential_client_sends_secret_by_basic_auth_only(self):
        with override_settings(OPENAI_CLIENT_SECRET='s3cret'):
            _resp, _post, _params = self.start()
            tokens = {'access_token': 'a', 'id_token': id_token(_params['nonce']), 'scope': 'openid'}
            with mock.patch.object(chatgpt.requests, 'post', return_value=token_response(tokens)) as post:
                self.callback({'state': _params['state'], 'code': 'c'})
        self.assertEqual(post.call_args.kwargs['auth'], (CLIENT, 's3cret'))
        self.assertNotIn('client_secret', post.call_args.kwargs['data'])

    def test_access_token_refreshes_when_expired_and_keeps_rotated_refresh(self):
        self._complete()
        AIAccount.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
        fresh = {'access_token': 'access-2', 'refresh_token': 'refresh-2', 'expires_in': 3600,
                 'scope': 'openid offline_access resource.invoke chatgpt.tokens.use.direct'}
        with mock.patch.object(chatgpt.requests, 'post', return_value=token_response(fresh)) as post:
            self.assertEqual(chatgpt.access_token_for(self.user), 'access-2')
        self.assertEqual(post.call_args.kwargs['data']['grant_type'], 'refresh_token')
        self.assertEqual(post.call_args.kwargs['data']['refresh_token'], 'refresh-1')
        account = AIAccount.objects.get(user=self.user)
        self.assertEqual(crypto.decrypt(account.refresh_token_encrypted), 'refresh-2')
        with mock.patch.object(chatgpt.requests, 'post') as post:
            self.assertEqual(chatgpt.access_token_for(self.user), 'access-2')
        post.assert_not_called()

    def test_tokens_are_per_person(self):
        self._complete()
        self.assertIsNone(chatgpt.access_token_for(self.other))

    def test_disconnect_revokes_and_removes_only_your_own(self):
        self._complete()
        AIAccount.objects.create(user=self.other, provider='openai')
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        discovery = mock.Mock()
        discovery.json.return_value = {'revocation_endpoint': 'https://auth.openai.com/oauth/revoke'}
        with mock.patch.object(chatgpt.requests, 'get', return_value=discovery), \
                mock.patch.object(chatgpt.requests, 'post', return_value=token_response({})) as post:
            resp = self.client.delete(reverse('connections_api:ai-account-disconnect', args=['openai']))
        self.assertEqual(resp.status_code, 204)
        self.assertEqual(post.call_args.kwargs['data']['token'], 'refresh-1')
        self.assertFalse(AIAccount.objects.filter(user=self.user).exists())
        self.assertTrue(AIAccount.objects.filter(user=self.other).exists())

    def test_disconnect_still_works_when_openai_cant_be_reached(self):
        self._complete()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        with mock.patch.object(chatgpt.requests, 'get', side_effect=chatgpt.requests.ConnectionError):
            resp = self.client.delete(reverse('connections_api:ai-account-disconnect', args=['openai']))
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(AIAccount.objects.exists())


class ChatGPTSwitchTests(APITestCase):
    def setUp(self):
        cache.clear()
        user = User.objects.create_user(username='me', password='pw123456!')
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=user).key}')

    @override_settings(CHATGPT_CONNECT_ENABLED=True, OPENAI_CLIENT_ID='')
    def test_needs_a_client_id_as_well_as_the_switch(self):
        resp = self.client.post(reverse('connections_api:ai-account-connect', args=['openai']))
        self.assertEqual(resp.status_code, 503)
        accounts = self.client.get(reverse('connections_api:ai-accounts')).json()['accounts']
        self.assertFalse(accounts[0]['available'])

    @override_settings(CHATGPT_CONNECT_ENABLED=False, OPENAI_CLIENT_ID=CLIENT)
    def test_off_switch_wins(self):
        resp = self.client.post(reverse('connections_api:ai-account-connect', args=['openai']))
        self.assertEqual(resp.status_code, 503)


class CryptoTests(APITestCase):
    def test_round_trip_and_unreadable(self):
        sealed = crypto.encrypt('secret-token')
        self.assertNotIn('secret-token', sealed)
        self.assertEqual(crypto.decrypt(sealed), 'secret-token')
        self.assertEqual(crypto.decrypt('garbage'), '')
        self.assertEqual(crypto.encrypt(''), '')

    def test_dedicated_key(self):
        from cryptography.fernet import Fernet
        key = Fernet.generate_key().decode()
        with override_settings(AI_ACCOUNT_ENCRYPTION_KEY=key):
            sealed = crypto.encrypt('x')
            self.assertEqual(Fernet(key).decrypt(sealed.encode()), b'x')
