"""
Tests for the Auth app.

Covers the registration/user serializers, every authentication API endpoint
(csrf, signin, register, logout, init, user-update), and the protections on
the anonymous ones: CSRF, the per-account lockout and the per-IP rate limits.
"""

import json
from io import StringIO
from types import SimpleNamespace

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.Auth.api import views as auth_views
from apps.Auth.api.serializers import RegisterSerializer, UserSerializer
from apps.Auth.api.throttles import (
    GlobalRegisterRateThrottle,
    LoginRateThrottle,
    RegisterRateThrottle,
    client_ip,
)

User = get_user_model()


class RegisterSerializerTests(APITestCase):
    """Validation rules enforced by RegisterSerializer."""

    def _base_data(self, **overrides):
        data = {
            'username': 'alice',
            'email': 'alice@example.com',
            'password': 'sup3rSecret!',
            'password_confirmation': 'sup3rSecret!',
        }
        data.update(overrides)
        return data

    def test_valid_payload_creates_user(self):
        serializer = RegisterSerializer(data=self._base_data())
        self.assertTrue(serializer.is_valid(), serializer.errors)
        user = serializer.save()
        self.assertEqual(user.username, 'alice')
        self.assertEqual(user.email, 'alice@example.com')
        # Password must be hashed, never stored in the clear.
        self.assertTrue(user.check_password('sup3rSecret!'))
        self.assertNotEqual(user.password, 'sup3rSecret!')

    def test_password_mismatch_is_rejected(self):
        serializer = RegisterSerializer(
            data=self._base_data(password_confirmation='different!')
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn('password_confirmation', serializer.errors)

    def test_duplicate_username_is_rejected(self):
        User.objects.create_user(username='alice', password='whatever123')
        serializer = RegisterSerializer(data=self._base_data())
        self.assertFalse(serializer.is_valid())
        self.assertIn('username', serializer.errors)

    def test_duplicate_email_is_rejected_case_insensitively(self):
        User.objects.create_user(
            username='bob', email='ALICE@example.com', password='whatever123'
        )
        serializer = RegisterSerializer(data=self._base_data())
        self.assertFalse(serializer.is_valid())
        self.assertIn('email', serializer.errors)

    def test_weak_password_is_rejected(self):
        serializer = RegisterSerializer(
            data=self._base_data(password='password', password_confirmation='password')
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn('password', serializer.errors)


class UserSerializerTests(APITestCase):
    """Read-only representation returned to the SPA."""

    def test_name_falls_back_to_username(self):
        user = User.objects.create_user(username='carol', password='whatever123')
        data = UserSerializer(user).data
        self.assertEqual(data['name'], 'carol')
        self.assertEqual(data['username'], 'carol')

    def test_name_uses_full_name_when_available(self):
        user = User.objects.create_user(
            username='dave', password='whatever123',
            first_name='Dave', last_name='Smith',
        )
        data = UserSerializer(user).data
        self.assertEqual(data['name'], 'Dave Smith')

    def test_username_is_writable(self):
        user = User.objects.create_user(username='erin', password='whatever123')
        serializer = UserSerializer(user, data={'username': 'erin2'}, partial=True)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        updated = serializer.save()
        self.assertEqual(updated.username, 'erin2')


class SigninViewTests(APITestCase):
    def setUp(self):
        self.url = reverse('auth_api:signin')
        self.user = User.objects.create_user(
            username='frank', email='frank@example.com', password='correct-horse-9'
        )

    def test_valid_credentials_return_token_and_user(self):
        resp = self.client.post(
            self.url, {'username': 'frank', 'password': 'correct-horse-9'}
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('token', resp.data)
        self.assertEqual(resp.data['user']['username'], 'frank')
        # A token row must be created and match the returned key.
        token = Token.objects.get(user=self.user)
        self.assertEqual(token.key, resp.data['token'])

    def test_wrong_password_returns_401(self):
        resp = self.client.post(
            self.url, {'username': 'frank', 'password': 'wrong'}
        )
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(Token.objects.filter(user=self.user).exists())

    def test_missing_fields_return_400(self):
        resp = self.client.post(self.url, {'username': 'frank'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_signin_is_idempotent_on_token(self):
        first = self.client.post(
            self.url, {'username': 'frank', 'password': 'correct-horse-9'}
        )
        second = self.client.post(
            self.url, {'username': 'frank', 'password': 'correct-horse-9'}
        )
        self.assertEqual(first.data['token'], second.data['token'])


class RegisterViewTests(APITestCase):
    def setUp(self):
        self.url = reverse('auth_api:register')

    def test_register_creates_user_and_returns_token(self):
        resp = self.client.post(self.url, {
            'username': 'grace',
            'email': 'grace@example.com',
            'password': 'sup3rSecret!',
            'password_confirmation': 'sup3rSecret!',
        })
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertIn('token', resp.data)
        self.assertEqual(resp.data['user']['username'], 'grace')
        self.assertTrue(User.objects.filter(username='grace').exists())

    def test_register_with_invalid_data_returns_400(self):
        resp = self.client.post(self.url, {
            'username': 'grace',
            'email': 'not-an-email',
            'password': 'x',
            'password_confirmation': 'y',
        })
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(username='grace').exists())


class LogoutViewTests(APITestCase):
    def setUp(self):
        self.url = reverse('auth_api:logout')
        self.user = User.objects.create_user(username='heidi', password='correct-horse-9')
        self.token = Token.objects.create(user=self.user)

    def test_logout_requires_authentication(self):
        resp = self.client.post(self.url)
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_deletes_token(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        resp = self.client.post(self.url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertFalse(Token.objects.filter(user=self.user).exists())


class InitViewTests(APITestCase):
    def setUp(self):
        self.url = reverse('auth_api:init')
        self.user = User.objects.create_user(username='ivan', password='correct-horse-9')

    def test_unauthenticated_reports_not_authenticated(self):
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertFalse(resp.data['isAuthenticated'])
        self.assertIsNone(resp.data['user'])

    def test_authenticated_returns_user(self):
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data['isAuthenticated'])
        self.assertEqual(resp.data['user']['username'], 'ivan')


class UserUpdateViewTests(APITestCase):
    def setUp(self):
        self.url = reverse('auth_api:user-update')
        self.user = User.objects.create_user(
            username='judy', email='judy@example.com', password='correct-horse-9'
        )

    def test_update_requires_authentication(self):
        resp = self.client.patch(self.url, {'email': 'new@example.com'})
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_authenticated_user_can_update_email(self):
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        resp = self.client.patch(self.url, {'email': 'new@example.com'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'new@example.com')


class CsrfProtectionTests(APITestCase):
    """Sign-in and register refuse a cross-site request.

    DRF's @api_view exempts views from Django's CSRF middleware and only
    re-checks it for an already-authenticated session, so without the views'
    csrf_protect an attacker's page could sign a visitor into an account the
    attacker controls (login CSRF).
    """

    def setUp(self):
        cache.clear()
        self.client = self.client_class(enforce_csrf_checks=True)
        User.objects.create_user(username='kim', password='correct-horse-9')

    def _csrf_token(self):
        self.client.get(reverse('auth_api:csrf'))
        return self.client.cookies['csrftoken'].value

    def test_signin_without_a_csrf_token_is_rejected(self):
        resp = self.client.post(
            reverse('auth_api:signin'),
            {'username': 'kim', 'password': 'correct-horse-9'},
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_register_without_a_csrf_token_is_rejected(self):
        resp = self.client.post(reverse('auth_api:register'), {
            'username': 'lee',
            'email': 'lee@example.com',
            'password': 'sup3rSecret!',
            'password_confirmation': 'sup3rSecret!',
        })
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(User.objects.filter(username='lee').exists())

    def test_signin_with_the_csrf_token_succeeds(self):
        token = self._csrf_token()
        resp = self.client.post(
            reverse('auth_api:signin'),
            {'username': 'kim', 'password': 'correct-horse-9'},
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    # Production serves the SPA from another site (Amplify), which can never
    # read the API's csrftoken cookie; its browser-set Origin stands in.

    @override_settings(CSRF_TRUSTED_ORIGINS=['https://imagi.amplify.app'])
    def test_signin_from_the_trusted_cross_site_origin_succeeds(self):
        resp = self.client.post(
            reverse('auth_api:signin'),
            {'username': 'kim', 'password': 'correct-horse-9'},
            HTTP_ORIGIN='https://imagi.amplify.app',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    @override_settings(CSRF_TRUSTED_ORIGINS=['https://imagi.amplify.app'])
    def test_register_from_the_trusted_cross_site_origin_succeeds(self):
        resp = self.client.post(reverse('auth_api:register'), {
            'username': 'lee',
            'email': 'lee@example.com',
            'password': 'sup3rSecret!',
            'password_confirmation': 'sup3rSecret!',
        }, HTTP_ORIGIN='https://imagi.amplify.app')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

    @override_settings(CSRF_TRUSTED_ORIGINS=['https://imagi.amplify.app'])
    def test_signin_from_an_untrusted_origin_without_a_token_is_rejected(self):
        for origin in ('https://evil.example', 'https://imagi.amplify.app.evil.example', 'null'):
            resp = self.client.post(
                reverse('auth_api:signin'),
                {'username': 'kim', 'password': 'correct-horse-9'},
                HTTP_ORIGIN=origin,
            )
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN, origin)

    @override_settings(CSRF_TRUSTED_ORIGINS=['http://testserver'])
    def test_a_same_origin_request_still_needs_the_token(self):
        resp = self.client.post(
            reverse('auth_api:signin'),
            {'username': 'kim', 'password': 'correct-horse-9'},
            HTTP_ORIGIN='http://testserver',
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)


# The per-IP throttle is lifted for the lockout tests so that only the
# per-account counter is under test.
@patch.object(LoginRateThrottle, 'THROTTLE_RATES', {'auth_signin': '1000/min'})
class FailedLoginLockoutTests(APITestCase):
    """Repeated failures against one account are refused for a while."""

    def setUp(self):
        cache.clear()
        self.url = reverse('auth_api:signin')
        self.user = User.objects.create_user(username='mia', password='correct-horse-9')

    def _fail(self, times, username='mia'):
        for _ in range(times):
            self.client.post(self.url, {'username': username, 'password': 'wrong'})

    def test_account_is_locked_after_the_failure_limit(self):
        self._fail(auth_views.FAILED_LOGIN_LIMIT)
        # Even the right password is refused while locked.
        resp = self.client.post(
            self.url, {'username': 'mia', 'password': 'correct-horse-9'}
        )
        self.assertEqual(resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertFalse(Token.objects.filter(user=self.user).exists())

    def test_lockout_ignores_username_case_and_whitespace(self):
        self._fail(auth_views.FAILED_LOGIN_LIMIT, username=' MIA ')
        resp = self.client.post(
            self.url, {'username': 'mia', 'password': 'correct-horse-9'}
        )
        self.assertEqual(resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_a_success_clears_earlier_failures(self):
        self._fail(auth_views.FAILED_LOGIN_LIMIT - 1)
        ok = self.client.post(self.url, {'username': 'mia', 'password': 'correct-horse-9'})
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        self._fail(auth_views.FAILED_LOGIN_LIMIT - 1)
        again = self.client.post(self.url, {'username': 'mia', 'password': 'correct-horse-9'})
        self.assertEqual(again.status_code, status.HTTP_200_OK)

    def test_failures_on_one_account_do_not_lock_another(self):
        User.objects.create_user(username='noah', password='correct-horse-9')
        self._fail(auth_views.FAILED_LOGIN_LIMIT)
        resp = self.client.post(
            self.url, {'username': 'noah', 'password': 'correct-horse-9'}
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_cache_key_never_contains_the_username(self):
        key = auth_views._failed_login_key('mia')
        self.assertNotIn('mia', key)
        self.assertEqual(key, auth_views._failed_login_key(' MIA '))


class RateLimitTests(APITestCase):
    """Per-IP caps on the anonymous credential endpoints."""

    def setUp(self):
        cache.clear()

    @patch.object(LoginRateThrottle, 'THROTTLE_RATES', {'auth_signin': '3/min'})
    def test_signin_is_rate_limited_per_ip(self):
        url = reverse('auth_api:signin')
        codes = [
            self.client.post(url, {'username': f'user{i}', 'password': 'wrong'}).status_code
            for i in range(4)
        ]
        self.assertEqual(codes[:3], [status.HTTP_401_UNAUTHORIZED] * 3)
        self.assertEqual(codes[3], status.HTTP_429_TOO_MANY_REQUESTS)

    @patch.object(RegisterRateThrottle, 'THROTTLE_RATES', {'auth_register': '1/hour'})
    def test_register_is_rate_limited_per_ip(self):
        url = reverse('auth_api:register')
        payload = {
            'email': 'x@example.com',
            'password': 'sup3rSecret!',
            'password_confirmation': 'sup3rSecret!',
        }
        first = self.client.post(url, {**payload, 'username': 'first'})
        second = self.client.post(
            url, {**payload, 'username': 'second', 'email': 'y@example.com'}
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    @patch.object(LoginRateThrottle, 'THROTTLE_RATES', {})
    def test_a_missing_rate_setting_falls_back_to_the_default(self):
        # A project whose settings name no rate keeps its limit rather than
        # failing every sign-in with ImproperlyConfigured.
        self.assertEqual(LoginRateThrottle().rate, LoginRateThrottle.default_rate)

    @patch.object(LoginRateThrottle, 'THROTTLE_RATES', {'auth_signin': '3/min'})
    def test_signin_limit_holds_despite_a_changing_forwarded_prefix(self):
        # The left of X-Forwarded-For changes every request, as a spoofer (or a
        # variable-length proxy chain) would make it; the limit must still
        # accumulate, because the real client is read from the right.
        url = reverse('auth_api:signin')
        codes = [
            self.client.post(
                url, {'username': f'user{i}', 'password': 'wrong'},
                HTTP_X_FORWARDED_FOR=f'9.9.9.{i}, 8.8.8.8, 10.0.0.9',
            ).status_code
            for i in range(4)
        ]
        self.assertEqual(codes[:3], [status.HTTP_401_UNAUTHORIZED] * 3)
        self.assertEqual(codes[3], status.HTTP_429_TOO_MANY_REQUESTS)

    @patch.object(LoginRateThrottle, 'THROTTLE_RATES', {'auth_signin': '3/min'})
    def test_signin_limit_is_separate_for_each_client_ip(self):
        url = reverse('auth_api:signin')
        for _ in range(3):
            self.client.post(
                url, {'username': 'u', 'password': 'wrong'},
                HTTP_X_FORWARDED_FOR='8.8.8.8, 10.0.0.9',
            )
        blocked = self.client.post(
            url, {'username': 'u', 'password': 'wrong'},
            HTTP_X_FORWARDED_FOR='8.8.8.8, 10.0.0.9',
        )
        fresh = self.client.post(
            url, {'username': 'u', 'password': 'wrong'},
            HTTP_X_FORWARDED_FOR='1.1.1.1, 10.0.0.9',
        )
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(fresh.status_code, status.HTTP_401_UNAUTHORIZED)

    @patch.object(RegisterRateThrottle, 'THROTTLE_RATES', {'auth_register': '100/hour'})
    @patch.object(
        GlobalRegisterRateThrottle, 'THROTTLE_RATES', {'auth_register_global': '1/hour'}
    )
    def test_registration_has_a_site_wide_cap_across_ips(self):
        # The per-IP cap is lifted high so only the global one is under test: a
        # second account from a different IP is still refused.
        url = reverse('auth_api:register')
        payload = {'password': 'sup3rSecret!', 'password_confirmation': 'sup3rSecret!'}
        first = self.client.post(
            url, {**payload, 'username': 'a', 'email': 'a@example.com'},
            HTTP_X_FORWARDED_FOR='8.8.8.1, 10.0.0.9',
        )
        second = self.client.post(
            url, {**payload, 'username': 'b', 'email': 'b@example.com'},
            HTTP_X_FORWARDED_FOR='1.1.1.1, 10.0.0.9',
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


class ClientIPResolutionTests(SimpleTestCase):
    """client_ip finds the real client at the right of the forwarded chain."""

    def _ip(self, forwarded=None, remote_addr='10.0.0.1'):
        meta = {'REMOTE_ADDR': remote_addr}
        if forwarded is not None:
            meta['HTTP_X_FORWARDED_FOR'] = forwarded
        return client_ip(SimpleNamespace(META=meta))

    def test_the_rightmost_public_address_is_the_client(self):
        # <client>, <private proxy hop> resolves to the public client.
        self.assertEqual(self._ip('8.8.8.8, 10.0.0.9'), '8.8.8.8')

    def test_a_spoofed_leading_address_is_ignored(self):
        # A caller prepends a fake IP; the edge appends the real one to its
        # right, so the fake never becomes the identity and both resolve same.
        spoofed = self._ip('9.9.9.9, 8.8.8.8, 10.0.0.9')
        other_spoof = self._ip('1.1.1.1, 8.8.8.8, 10.0.0.9')
        self.assertEqual(spoofed, '8.8.8.8')
        self.assertEqual(spoofed, other_spoof)

    def test_falls_back_to_remote_addr_without_a_public_hop(self):
        # An all-private chain (local dev) uses the connecting peer instead.
        self.assertEqual(
            self._ip('10.0.0.9, 192.168.1.1', remote_addr='172.16.0.4'), '172.16.0.4'
        )

    def test_falls_back_to_remote_addr_with_no_forwarded_header(self):
        self.assertEqual(self._ip(None, remote_addr='172.16.0.4'), '172.16.0.4')


@override_settings(DEBUG=True)
class SeedDevUserCommandTests(TestCase):
    """The local sign-in helper behind `dev-setup.sh dev-token`.

    --no-reset exists so reading a token can't silently rewrite the credentials
    in ~/.config/imagi/test-credentials.env; that is what these pin down.

    DEBUG is forced on for the class because the test runner sets it False, and
    the command refuses to run without it — that guard is what keeps this
    local-only, so it is asserted explicitly below rather than disabled.
    """

    def _run(self, **kwargs):
        out = StringIO()
        call_command('seed_dev_user', stdout=out, **kwargs)
        return out.getvalue()

    def test_print_token_emits_token_and_user_as_json(self):
        payload = json.loads(self._run(username='kim', password='pw-123', print_token=True))
        self.assertEqual(payload['user']['username'], 'kim')
        self.assertEqual(payload['token'], Token.objects.get(user__username='kim').key)

    def test_no_reset_leaves_password_and_email_untouched(self):
        User.objects.create_user(
            username='kim', email='kim@real.example', password='the-real-password'
        )

        payload = json.loads(self._run(username='kim', no_reset=True, print_token=True))

        user = User.objects.get(username='kim')
        self.assertTrue(user.check_password('the-real-password'))
        self.assertEqual(user.email, 'kim@real.example')
        self.assertEqual(payload['token'], Token.objects.get(user=user).key)

    def test_without_no_reset_an_existing_account_is_overwritten(self):
        # The documented escape hatch — and the reason --no-reset is the default
        # path for dev-token.
        User.objects.create_user(
            username='kim', email='kim@real.example', password='the-real-password'
        )

        self._run(username='kim', password='fallback-pw', email='kim@localhost.invalid')

        user = User.objects.get(username='kim')
        self.assertTrue(user.check_password('fallback-pw'))
        self.assertEqual(user.email, 'kim@localhost.invalid')

    def test_no_reset_fails_when_the_account_does_not_exist(self):
        with self.assertRaises(CommandError):
            self._run(username='nobody', no_reset=True, print_token=True)

    @override_settings(DEBUG=False)
    def test_refuses_to_run_outside_debug(self):
        with self.assertRaises(CommandError):
            self._run(username='kim', password='pw-123')


class SignEveryoneOutMigrationTests(TestCase):
    """After Railway's 2026-10-21 incident the database password may have
    leaked, and with it every sign-in token; this migration voids them all."""

    def test_deletes_every_token_and_session(self):
        from importlib import import_module

        from django.apps import apps
        from django.contrib.sessions.backends.db import SessionStore
        from django.contrib.sessions.models import Session

        migration = import_module('apps.Auth.migrations.0001_sign_everyone_out')
        for name in ('ana', 'ben'):
            Token.objects.create(user=User.objects.create_user(username=name, password='pw-12345'))
        SessionStore().create()

        migration.sign_everyone_out(apps, None)

        self.assertFalse(Token.objects.exists())
        self.assertFalse(Session.objects.exists())
        self.assertEqual(User.objects.count(), 2)
