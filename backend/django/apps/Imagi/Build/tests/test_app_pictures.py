"""
Tests for app_pictures: when an app's date moves and its picture is retaken.

Taking the picture itself needs a browser and the app's dev servers, so shoot()
and _running_app stand aside here.
"""

import os
from contextlib import nullcontext
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from apps.Imagi.Build.api.views import _apply_task_worktree
from apps.Imagi.Build.models import AgentConversation
from apps.Imagi.Build.services import app_pictures
from apps.Imagi.Build.services.preview_service import browser_env
from apps.Imagi.Build.services.version_control_service import (
    VersionControlService,
    task_worktree_path,
)
from apps.Imagi.ProjectManager.models import Project, ProjectPicture

from .test_task_worktrees import GitRepoTestMixin


class AppPictureTestCase(GitRepoTestMixin, TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user('pictures', password='pw123456')
        self.repo = self._make_repo()
        self.project = Project.objects.create(
            user=self.user, name='Little Loaf', project_path=self.repo,
            generation_status='completed',
        )
        self.long_ago = timezone.now() - timedelta(days=30)
        Project.objects.filter(pk=self.project.pk).update(updated_at=self.long_ago)

    def edited(self):
        self.project.refresh_from_db()
        return self.project.updated_at > self.long_ago


class EditedDateTests(AppPictureTestCase):
    """The projects page says when each app was last edited."""

    def _land(self, write):
        conversation = AgentConversation.objects.create(
            user=self.user, project_id=self.project.id, kind='task',
        )
        VersionControlService().create_task_worktree(self.repo, conversation.id)
        if write:
            self._write_commit(task_worktree_path(self.repo, conversation.id), 'page.txt', 'hi', 'a page')
        _apply_task_worktree(conversation, self.project)

    def test_a_thread_whose_work_lands_edits_the_app(self):
        self._land(write=True)
        self.assertTrue(self.edited())

    def test_a_thread_that_changed_nothing_does_not(self):
        self._land(write=False)
        self.assertFalse(self.edited())

    def test_going_back_to_an_earlier_version_edits_the_app(self):
        first = app_pictures.head_commit(self.repo)
        self._write_commit(self.repo, 'page.txt', 'hi', 'a page')
        VersionControlService().reset_to_version(self.user, self.project.id, first)
        self.assertTrue(self.edited())


@override_settings(APP_PICTURES=True)
class PictureTests(AppPictureTestCase):
    def _take(self, image=b'one'):
        with patch.object(app_pictures, 'shoot', return_value=image), \
                patch.object(app_pictures, '_running_app', return_value=nullcontext('http://app')):
            return app_pictures.take_picture(self.project)

    def test_keeps_one_picture_and_retakes_it_only_when_the_app_changed(self):
        self.assertTrue(self._take())
        self.assertFalse(self._take(b'again'))
        self._write_commit(self.repo, 'page.txt', 'hi', 'a page')
        self.assertTrue(self._take(b'two'))
        picture = ProjectPicture.objects.get()
        self.assertEqual(bytes(picture.image), b'two')
        self.assertEqual(picture.version, app_pictures.head_commit(self.repo))

    def test_asks_for_one_only_when_missing_or_out_of_date(self):
        with patch.object(app_pictures, '_queue') as queue:
            self.assertTrue(app_pictures.ensure_current(self.project, ''))
            self.assertTrue(app_pictures.ensure_current(self.project, 'older'))
            self.assertEqual(queue.call_count, 2)
            self.assertFalse(app_pictures.ensure_current(
                self.project, app_pictures.head_commit(self.repo)))
            self.assertEqual(queue.call_count, 2)

    def test_waits_for_the_first_build(self):
        self.project.generation_status = 'generating'
        with patch.object(app_pictures, '_queue') as queue:
            self.assertTrue(app_pictures.ensure_current(self.project, ''))
        queue.assert_not_called()

    def test_sees_a_home_page_that_is_not_committed_yet(self):
        os.makedirs(os.path.join(self.repo, 'frontend'))
        committed = self._write_commit(self.repo, 'frontend/home.tsx', 'starter', 'scaffold')
        self.assertEqual(app_pictures.app_version(self.repo), committed)
        with open(os.path.join(self.repo, 'frontend/home.tsx'), 'w') as f:
            f.write('the real one')
        changed = app_pictures.app_version(self.repo)
        self.assertNotEqual(changed, committed)
        self.assertLessEqual(len(changed), ProjectPicture._meta.get_field('version').max_length)

    def test_tries_a_failed_picture_again_then_leaves_it_until_the_app_changes(self):
        def fail():
            with patch.object(app_pictures, 'take_picture', side_effect=app_pictures.PictureError('blank')), \
                    patch.object(app_pictures, 'close_old_connections'), \
                    patch.object(app_pictures, '_queue_after') as again:
                app_pictures._run(self.project.pk)
            return again.called

        with patch.object(app_pictures, '_queue') as queue:
            self.assertTrue(fail())
            self.assertTrue(app_pictures.ensure_current(self.project, ''))
            self.assertTrue(fail())
            self.assertFalse(fail())
            self.assertFalse(app_pictures.ensure_current(self.project, ''))
            queue.assert_not_called()
            with patch.object(app_pictures, '_queue_after'):
                app_pictures.app_changed(self.project.pk)
            self.assertTrue(app_pictures.ensure_current(self.project, ''))
            queue.assert_called_once()

    def test_a_new_apps_first_picture_does_not_wait(self):
        with patch.object(app_pictures, '_queue_after') as queue:
            app_pictures.app_changed(self.project.pk)
            self._take()
            app_pictures.app_changed(self.project.pk)
        self.assertEqual(
            [call.args[0] for call in queue.call_args_list],
            [app_pictures.FIRST_SETTLE_S, app_pictures.SETTLE_S],
        )

    def test_catches_up_on_what_the_projects_page_would_miss(self):
        self._take()
        bare = Project.objects.create(
            user=self.user, name='No Picture', project_path=self.repo, generation_status='completed',
        )
        Project.objects.create(
            user=User.objects.create_user('someone', password='pw123456'), name='Theirs',
            project_path=self.repo, generation_status='completed',
        )

        class Now:
            def __init__(self, target, **_kwargs):
                self.start = target

        with patch.object(app_pictures.threading, 'Thread', Now), \
                patch.object(app_pictures, 'close_old_connections'), \
                patch.object(app_pictures, '_queue') as queue:
            app_pictures.catch_up(self.user)
        queue.assert_called_once_with(bare.pk)

    def test_a_burst_of_changes_takes_one_picture(self):
        with patch.object(app_pictures, 'FIRST_SETTLE_S', 0.05), patch.object(app_pictures, '_queue') as queue:
            for _ in range(3):
                app_pictures.app_changed(self.project.pk)
            app_pictures._timers[self.project.pk].join(2)
        queue.assert_called_once_with(self.project.pk)


class BrowserEnvTests(SimpleTestCase):
    def test_a_browsers_home_is_its_own_profile(self):
        """The sandbox user can't write in the server's home, and Chromium can
        die as it starts when its home is closed to it."""
        with patch.dict(os.environ, {'HOME': '/root', 'OPENAI_API_KEY': 'secret'}):
            env = browser_env('/tmp/profile')
        self.assertEqual(env['HOME'], '/tmp/profile')
        self.assertNotIn('OPENAI_API_KEY', env)
