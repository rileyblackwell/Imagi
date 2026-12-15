"""One token per sign-in: signing out on one device leaves the others signed in.

Imagi-only (generated apps keep one account-wide token), so these live beside
tests.py rather than in it; tests.py's test names are mirrored by the template.
"""
from django.contrib.auth import get_user_model
from django.test import RequestFactory
from django.urls import reverse
from asgiref.sync import async_to_sync
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.Auth.models import SignInToken

User = get_user_model()


class PerDeviceSignInTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='riley', password='correct-horse-9')

    def _sign_in(self):
        self.client.credentials()
        resp = self.client.post(
            reverse('auth_api:signin'), {'username': 'riley', 'password': 'correct-horse-9'}
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        return resp.data['token']

    def _is_signed_in(self, key):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {key}')
        return self.client.get(reverse('auth_api:init')).status_code == status.HTTP_200_OK

    def test_each_sign_in_gets_its_own_token(self):
        phone, laptop = self._sign_in(), self._sign_in()
        self.assertNotEqual(phone, laptop)
        self.assertEqual(SignInToken.objects.filter(user=self.user).count(), 2)
        # No account-wide token is made any more.
        self.assertFalse(Token.objects.filter(user=self.user).exists())

    def test_signing_out_on_one_device_keeps_the_other_signed_in(self):
        phone, laptop = self._sign_in(), self._sign_in()

        self.client.credentials(HTTP_AUTHORIZATION=f'Token {laptop}')
        self.assertEqual(self.client.post(reverse('auth_api:logout')).status_code, 200)

        self.assertFalse(self._is_signed_in(laptop))
        self.assertTrue(self._is_signed_in(phone))
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {phone}')
        self.assertEqual(self.client.get(reverse('auth_api:init')).data['user']['username'], 'riley')

    def test_an_older_account_wide_token_still_works_and_signs_out(self):
        legacy = Token.objects.create(user=self.user)
        self.assertTrue(self._is_signed_in(legacy.key))

        self.client.credentials(HTTP_AUTHORIZATION=f'Token {legacy.key}')
        self.client.post(reverse('auth_api:logout'))
        self.assertFalse(Token.objects.filter(key=legacy.key).exists())
        self.assertFalse(self._is_signed_in(legacy.key))

    def test_an_unknown_token_is_refused(self):
        self.assertFalse(self._is_signed_in('0' * 40))

    def test_a_deactivated_account_is_refused(self):
        key = self._sign_in()
        self.user.is_active = False
        self.user.save(update_fields=['is_active'])
        self.assertFalse(self._is_signed_in(key))

    def test_the_streaming_agent_endpoint_accepts_a_sign_in_token(self):
        from apps.Imagi.Build.api.views import _authenticate_stream_request

        key = self._sign_in()
        request = RequestFactory().post('/', HTTP_AUTHORIZATION=f'Token {key}')
        self.assertEqual(async_to_sync(_authenticate_stream_request)(request), self.user)

        bad = RequestFactory().post('/', HTTP_AUTHORIZATION='Token nope')
        self.assertIsNone(async_to_sync(_authenticate_stream_request)(bad))
