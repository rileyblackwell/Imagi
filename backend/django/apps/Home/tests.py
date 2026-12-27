"""Tests for the ops/diagnostic endpoints."""

import os
import subprocess
import sys
from unittest.mock import patch

from django.conf import settings
from django.test import SimpleTestCase, TestCase
from django.urls import reverse


class VersionInfoBinariesTests(TestCase):
    """The version endpoint reports the workspace's external programs.

    These exist because a missing binary is invisible everywhere else: the
    image installs git/node/npm/chromium on purpose, the developer's machine
    has them anyway, and nothing in the test suite runs inside the image. When
    git went missing in production, the only symptom was subagents that never
    said anything.
    """

    def test_missing_binary_is_named(self):
        """A binary that is not on PATH is listed, not silently omitted."""
        with patch('apps.Home.api.views.shutil.which', return_value=None):
            body = self.client.get(reverse('home_ops:version_web')).json()

        self.assertIn('git', body['missing_binaries'])
        self.assertIsNone(body['binaries']['git'])

    def test_env_pinned_binary_is_checked_at_its_pinned_path(self):
        """chromium is found by env var, not PATH — a stale pin reads missing."""
        with patch.dict(
            'os.environ', {'BROWSER_PREVIEW_EXECUTABLE': '/nope/chromium'}
        ):
            body = self.client.get(reverse('home_ops:version_web')).json()

        self.assertIn('chromium', body['missing_binaries'])

    def test_missing_binaries_is_empty_when_all_present(self):
        with patch(
            'apps.Home.api.views.shutil.which', side_effect=lambda n: f'/usr/bin/{n}'
        ), patch.dict(
            'os.environ', {'BROWSER_PREVIEW_EXECUTABLE': __file__}
        ):
            body = self.client.get(reverse('home_ops:version_web')).json()

        self.assertEqual(body['missing_binaries'], [])

    def test_both_tiers_answer(self):
        """Same view under both prefixes: you can compare web against workspace."""
        for name in ('home_ops:version_web', 'home_ops:version_workspace'):
            with self.subTest(route=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                self.assertIn('missing_binaries', response.json())


class DatabaseStatusDisclosureTests(TestCase):
    """The health endpoints are AllowAny, so a DB error must not describe itself.

    A libpq connection failure names the internal database host, its resolved
    address, the port and the role — exactly what an unauthenticated caller
    should not learn, and available precisely when the deployment is degraded.
    """

    def test_healthy_database_reports_connected(self):
        response = self.client.get(reverse('home_api:health_check'))
        self.assertEqual(response.json()['database'], 'connected')

    def test_database_error_is_not_described_to_the_caller(self):
        boom = Exception(
            'connection to server at "postgres.railway.internal" (fd12::1), '
            'port 5432 failed: FATAL: password authentication failed for user "postgres"'
        )
        with patch('apps.Home.api.views.get_user_model') as get_model:
            get_model.return_value.objects.exists.side_effect = boom
            response = self.client.get(reverse('home_api:health_check'))

        body = response.json()
        self.assertEqual(body['database'], 'error')
        serialized = str(body)
        self.assertNotIn('postgres.railway.internal', serialized)
        self.assertNotIn('5432', serialized)
        self.assertNotIn('password authentication', serialized)


class DatabaseConnectionLifetimeTests(SimpleTestCase):
    """Production must not keep database connections open between requests.

    ASGI gives each request its own thread and Django keeps connections per
    thread, so a persistent one is never picked up again. With CONN_MAX_AGE at
    600, health checks alone left idle connections piling up on Postgres.
    """

    def test_postgres_connections_close_with_the_request(self):
        # Tests run on SQLite, so load the settings afresh the way production
        # does, with DATABASE_URL set. Nothing connects to it.
        env = {
            **os.environ,
            'DATABASE_URL': 'postgres://user:pw@db.invalid:5432/imagi',
            'DJANGO_SECRET_KEY': 'test-only',
        }
        result = subprocess.run(
            [sys.executable, '-c',
             'from imagi.settings import DATABASES as d;'
             'print(d["default"]["ENGINE"], d["default"].get("CONN_MAX_AGE", 0))'],
            cwd=settings.BASE_DIR, env=env, capture_output=True, text=True, check=True,
        )

        self.assertEqual(
            result.stdout.split(), ['django.db.backends.postgresql', '0'],
        )
