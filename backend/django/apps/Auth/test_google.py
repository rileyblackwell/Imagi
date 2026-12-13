"""Google sign-in: the on/off switch and one account per Google user.

Kept out of tests.py, which generated apps copy (see test_prebuilt_auth).
"""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.Auth.models import SocialIdentity

User = get_user_model()


class GoogleSignInTests(APITestCase):
    """The Google sign-in switch: off by default, and a clear answer either way."""

    def setUp(self):
        cache.clear()

    def test_sign_in_options_report_google_off_by_default(self):
        resp = self.client.get(reverse('google_sign_in_api:options'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {'google': {'available': False}})

    def test_google_sign_in_says_not_set_up_while_off(self):
        resp = self.client.post(reverse('google_sign_in_api:start'))
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.json()['detail'], "Google sign-in isn't set up yet.")

    @override_settings(GOOGLE_SIGNIN_ENABLED=True, GOOGLE_OAUTH_CLIENT_ID='id',
                       GOOGLE_OAUTH_CLIENT_SECRET='secret')
    def test_switching_on_is_configuration(self):
        resp = self.client.get(reverse('google_sign_in_api:options'))
        self.assertEqual(resp.json(), {'google': {'available': True}})
        resp = self.client.post(reverse('google_sign_in_api:start'))
        self.assertEqual(resp.status_code, 501)

    @override_settings(GOOGLE_SIGNIN_ENABLED=True, GOOGLE_OAUTH_CLIENT_ID='',
                       GOOGLE_OAUTH_CLIENT_SECRET='')
    def test_flag_without_credentials_stays_off(self):
        resp = self.client.get(reverse('google_sign_in_api:options'))
        self.assertEqual(resp.json(), {'google': {'available': False}})


class SocialIdentityTests(TestCase):
    """One account, many ways in: identities attach to one existing user."""

    def test_one_google_identity_per_account_and_per_google_user(self):
        a = User.objects.create_user(username='a', email='a@example.com', password='pw123456!')
        b = User.objects.create_user(username='b', email='b@example.com', password='pw123456!')
        SocialIdentity.objects.create(user=a, provider='google', subject='sub-1',
                                      email='a@example.com', email_verified=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            SocialIdentity.objects.create(user=b, provider='google', subject='sub-1')
        with self.assertRaises(IntegrityError), transaction.atomic():
            SocialIdentity.objects.create(user=a, provider='google', subject='sub-2')
        self.assertEqual(a.social_identities.count(), 1)

