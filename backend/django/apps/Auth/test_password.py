"""Changing your password from Settings.

Kept out of tests.py, which generated apps copy (see test_prebuilt_auth).
"""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

User = get_user_model()


class ChangePasswordTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username='me', password='Old-pass-123!')
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.url = reverse('account_api:change-password')

    def test_changes_password_with_the_right_current_one(self):
        resp = self.client.post(self.url, {'current_password': 'Old-pass-123!',
                                           'new_password': 'New-pass-456!'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('New-pass-456!'))

    def test_wrong_current_password(self):
        resp = self.client.post(self.url, {'current_password': 'nope',
                                           'new_password': 'New-pass-456!'}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('current_password', resp.json())
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Old-pass-123!'))

    def test_weak_new_password(self):
        resp = self.client.post(self.url, {'current_password': 'Old-pass-123!',
                                           'new_password': '123'}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('new_password', resp.json())

    def test_requires_sign_in(self):
        self.client.credentials()
        resp = self.client.post(self.url, {}, format='json')
        self.assertEqual(resp.status_code, 401)
