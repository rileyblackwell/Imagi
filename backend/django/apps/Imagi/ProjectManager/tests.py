"""
Tests for the ProjectManager app.

These focus on the logic that is safe and fast to exercise: the Project model
(slug/path generation, validation, soft vs hard delete), the create serializer,
the management service, and the REST API. The heavy filesystem/subprocess work
performed by ProjectCreationService is mocked out so the suite stays fast and
does not pollute the repository or depend on npm/Django scaffolding.
"""

import json
import os
import shutil
import tempfile
import threading
from unittest import mock
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.Imagi.ProjectManager.models import Project, ProjectPicture
from apps.Imagi.ProjectManager.services.project_management_service import (
    ProjectManagementService,
)

User = get_user_model()


def _scaffolded(project, on_files_ready=None):
    """Stands in for ProjectCreationService.create_project."""
    if on_files_ready is not None:
        on_files_ready(project)
    return project

# A business description long enough to pass the create serializer's
# MIN_DESCRIPTION_LENGTH validation (the description seeds the initial AI build).
VALID_DESCRIPTION = (
    'A subscription coffee roastery for remote workers. Customers are '
    'home-office professionals; we sell direct online with monthly plans.'
)

# A throwaway PROJECTS_ROOT so the services' os.makedirs() calls never touch
# the real repository. Created once for the module, removed at teardown.
_TMP_PROJECTS_ROOT = tempfile.mkdtemp(prefix='imagi_pm_tests_')


def tearDownModule():
    shutil.rmtree(_TMP_PROJECTS_ROOT, ignore_errors=True)


@override_settings(PROJECTS_ROOT=_TMP_PROJECTS_ROOT)
class ProjectModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='owner', password='pw123456')
        self.other = User.objects.create_user(username='other', password='pw123456')

    def test_slug_is_generated_from_name(self):
        project = Project.objects.create(user=self.user, name='My Cool App')
        self.assertEqual(project.slug, 'my-cool-app')

    def test_slug_is_made_unique(self):
        # The same name is only unique per-user, but slugs are unique globally,
        # so two different users picking the same name still get distinct slugs.
        first = Project.objects.create(user=self.user, name='Duplicate Name')
        second = Project.objects.create(user=self.other, name='Duplicate Name')
        self.assertEqual(first.slug, 'duplicate-name')
        self.assertEqual(second.slug, 'duplicate-name-1')

    def test_generated_directory_is_stored_relative(self):
        # The whole point of project_dir: nothing machine-specific on the row.
        project = Project.objects.create(user=self.user, name='Relative App')
        self.assertEqual(
            project.project_dir, os.path.join(self.user.username, project.slug)
        )
        self.assertFalse(os.path.isabs(project.project_dir))

    def test_project_path_follows_the_configured_root(self):
        # A row written under one root resolves under whichever root is
        # configured when it is read — the portability this replaced absolute
        # paths to get.
        project = Project.objects.create(user=self.user, name='Portable App')
        stored = project.project_dir

        with override_settings(PROJECTS_ROOT='/somewhere/else'):
            project.refresh_from_db()
            self.assertEqual(
                project.project_path, os.path.join('/somewhere/else', stored)
            )

    def test_assigning_a_path_under_the_root_stores_it_relative(self):
        with override_settings(PROJECTS_ROOT='/roots/projects'):
            project = Project(user=self.user, name='Assigned App')
            project.project_path = '/roots/projects/owner/assigned-app'
            self.assertEqual(project.project_dir, 'owner/assigned-app')
            self.assertEqual(
                project.project_path, '/roots/projects/owner/assigned-app'
            )

    def test_a_path_outside_the_root_is_kept_absolute(self):
        # Tests and PROJECTS_ROOT overrides point projects at temp directories;
        # those cannot be expressed relative to the root and must survive
        # round-tripping unchanged.
        with tempfile.TemporaryDirectory() as tmp:
            project = Project.objects.create(
                user=self.user, name='Outside App', project_path=tmp
            )
            project.refresh_from_db()
            self.assertEqual(project.project_dir, tmp)
            self.assertEqual(project.project_path, tmp)

    def test_blank_path_round_trips_as_empty(self):
        project = Project(user=self.user, name='Empty App')
        project.project_path = ''
        self.assertEqual(project.project_dir, '')
        self.assertEqual(project.project_path, '')


    def test_clean_rejects_short_names(self):
        project = Project(user=self.user, name='ab')
        with self.assertRaises(ValidationError):
            project.clean()

    def test_soft_delete_marks_inactive(self):
        project = Project.objects.create(user=self.user, name='Soft Delete')
        project.delete()
        project.refresh_from_db()
        self.assertFalse(project.is_active)
        self.assertTrue(Project.objects.filter(id=project.id).exists())

    def test_hard_delete_removes_row(self):
        project = Project.objects.create(user=self.user, name='Hard Delete')
        pid = project.id
        project.delete(hard_delete=True)
        self.assertFalse(Project.objects.filter(id=pid).exists())


@override_settings(PROJECTS_ROOT=_TMP_PROJECTS_ROOT)
class ProjectCreateSerializerTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='owner', password='pw123456')
        self.token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')

    def test_app_details_are_optional_and_saved_trimmed(self):
        from apps.Imagi.ProjectManager.api.serializers import (
            ProjectCreateSerializer,
        )

        request = type('R', (), {'user': self.user})()
        without = ProjectCreateSerializer(
            data={'name': 'No Details', 'description': VALID_DESCRIPTION},
            context={'request': request},
        )
        self.assertTrue(without.is_valid(), without.errors)
        self.assertEqual(without.save().app_details, '')

        with_details = ProjectCreateSerializer(
            data={
                'name': 'With Details',
                'description': VALID_DESCRIPTION,
                'app_details': '  Customers book a slot and pay online.  ',
            },
            context={'request': request},
        )
        self.assertTrue(with_details.is_valid(), with_details.errors)
        self.assertEqual(with_details.save().app_details, 'Customers book a slot and pay online.')

    def test_short_description_rejected(self):
        from apps.Imagi.ProjectManager.api.serializers import (
            ProjectCreateSerializer,
        )

        request = type('R', (), {'user': self.user})()
        serializer = ProjectCreateSerializer(
            data={'name': 'Short Description', 'description': 'too short'},
            context={'request': request},
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn('description', serializer.errors)


@override_settings(PROJECTS_ROOT=_TMP_PROJECTS_ROOT)
class ProjectManagementServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='owner', password='pw123456')
        self.other = User.objects.create_user(username='other', password='pw123456')
        self.service = ProjectManagementService(self.user)

    def test_get_active_projects_scoped_to_user(self):
        mine = Project.objects.create(user=self.user, name='Mine')
        Project.objects.create(user=self.other, name='Theirs')
        inactive = Project.objects.create(user=self.user, name='Archived')
        inactive.delete()  # soft delete
        active = list(self.service.get_active_projects())
        self.assertEqual(active, [mine])

    def test_get_project_returns_none_for_other_users_project(self):
        theirs = Project.objects.create(user=self.other, name='Theirs')
        self.assertIsNone(self.service.get_project(theirs.id))

    @patch.object(ProjectManagementService, '_delete_project_directory')
    def test_delete_project_removes_preview_sidecar_files(self, mock_dir):
        # PreviewService writes these next to the project directory, so they
        # survive the rmtree and have to be removed explicitly.
        project = Project.objects.create(user=self.user, name='Saturn')
        # A PID no live process holds: cleanup should skip the kill but still
        # remove the file.
        contents = {
            '_backend.log': 'Starting development server...',
            '_frontend.log': 'VITE ready in 300 ms',
            '_preview_ports.json': '{"frontend_port": 5174, "backend_port": 8080}',
            '_backend.pid': '999999',
            '_frontend.pid': '999999',
        }
        sidecars = []
        for suffix, body in contents.items():
            path = os.path.join(self.service.base_directory, f'Saturn{suffix}')
            with open(path, 'w') as f:
                f.write(body)
            sidecars.append(path)

        self.service.delete_project(project)

        for path in sidecars:
            self.assertFalse(os.path.exists(path), f'{path} was left behind')

    @patch.object(ProjectManagementService, '_delete_project_directory')
    def test_delete_project_removes_legacy_named_sidecar_files(self, mock_dir):
        # Older releases wrote these under a sanitized spelling of the name.
        project = Project.objects.create(user=self.user, name='My App')
        legacy = [
            os.path.join(self.service.base_directory, name)
            for name in ('My_App_server.pid', 'My_App_backend.log')
        ]
        for path in legacy:
            with open(path, 'w') as f:
                f.write('999999')

        self.service.delete_project(project)

        for path in legacy:
            self.assertFalse(os.path.exists(path), f'{path} was left behind')


    def test_delete_project_directory_leaves_the_shared_dependency_store_alone(self):
        # node_modules is a symlink into the shared store; deleting a project
        # must remove the link only, never walk or chmod what it points at.
        root = tempfile.mkdtemp(dir=_TMP_PROJECTS_ROOT)
        store_file = os.path.join(root, 'store', 'node_modules', 'vue', 'index.js')
        os.makedirs(os.path.dirname(store_file))
        with open(store_file, 'w') as f:
            f.write('export default {}')
        os.chmod(store_file, 0o644)
        frontend = os.path.join(root, 'project', 'frontend', 'vuejs')
        os.makedirs(os.path.join(frontend, 'src'))
        os.symlink(os.path.join(root, 'store', 'node_modules'), os.path.join(frontend, 'node_modules'))

        self.service._delete_project_directory(os.path.join(root, 'project'))

        self.assertFalse(os.path.lexists(os.path.join(root, 'project')))
        self.assertTrue(os.path.isfile(store_file))
        self.assertEqual(os.stat(store_file).st_mode & 0o777, 0o644)

    def test_delete_project_directory_removes_a_real_read_only_node_modules(self):
        # The fallback install puts a real node_modules in the project.
        root = tempfile.mkdtemp(dir=_TMP_PROJECTS_ROOT)
        package = os.path.join(root, 'project', 'frontend', 'vuejs', 'node_modules', 'vue')
        os.makedirs(package)
        locked = os.path.join(package, 'index.js')
        with open(locked, 'w') as f:
            f.write('export default {}')
        os.chmod(locked, 0o444)

        self.service._delete_project_directory(os.path.join(root, 'project'))

        self.assertFalse(os.path.exists(os.path.join(root, 'project')))

@override_settings(PROJECTS_ROOT=_TMP_PROJECTS_ROOT)
class ProjectManagerAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='owner', password='pw123456')
        self.other = User.objects.create_user(username='other', password='pw123456')
        self.token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')

    def test_list_requires_authentication(self):
        self.client.credentials()
        resp = self.client.get(reverse('project_manager:project-list'))
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_returns_only_own_active_projects(self):
        Project.objects.create(user=self.user, name='Mine One')
        Project.objects.create(user=self.other, name='Not Mine')
        archived = Project.objects.create(user=self.user, name='Archived')
        archived.delete()
        resp = self.client.get(reverse('project_manager:project-list'))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # The list endpoint is paginated, so projects live under "results".
        names = [p['name'] for p in resp.data['results']]
        self.assertEqual(names, ['Mine One'])

    def test_list_has_every_app_on_one_page(self):
        # The projects page counts and searches what it is given.
        for n in range(30):
            Project.objects.create(user=self.user, name=f'App {n}')
        resp = self.client.get(reverse('project_manager:project-list'))
        self.assertEqual(len(resp.data['results']), 30)
        self.assertIsNone(resp.data['next'])

    def test_list_exposes_the_slug_the_frontend_routes_on(self):
        # Two names one user may legitimately hold that derive to the same
        # slug on the client. The API has to send the disambiguated slugs, or
        # the two projects share a URL and one becomes unreachable.
        Project.objects.create(user=self.user, name='My App')
        Project.objects.create(user=self.user, name='My-App')
        resp = self.client.get(reverse('project_manager:project-list'))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        slugs = sorted(p['slug'] for p in resp.data['results'])
        self.assertEqual(slugs, ['my-app', 'my-app-1'])

    def test_slug_is_read_only(self):
        project = Project.objects.create(user=self.user, name='Rename Me')
        resp = self.client.patch(
            reverse('project_manager:project-detail', args=[project.pk]),
            {'slug': 'hijacked'},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        project.refresh_from_db()
        self.assertEqual(project.slug, 'rename-me')

    def test_is_active_is_read_only(self):
        # Deactivating through PATCH would skip the delete endpoint's cleanup
        # and free a plan slot while the project's files stay on disk.
        project = Project.objects.create(user=self.user, name='Keep Me')
        resp = self.client.patch(
            reverse('project_manager:project-detail', args=[project.pk]),
            {'is_active': False}, format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        project.refresh_from_db()
        self.assertTrue(project.is_active)

    def test_rename_rejects_a_name_already_in_use(self):
        Project.objects.create(user=self.user, name='Taken')
        project = Project.objects.create(user=self.user, name='Renaming')
        resp = self.client.patch(
            reverse('project_manager:project-detail', args=[project.pk]),
            {'name': 'Taken'}, format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        project.refresh_from_db()
        self.assertEqual(project.name, 'Renaming')

    def test_rename_to_its_own_name_is_allowed(self):
        project = Project.objects.create(user=self.user, name='Same')
        resp = self.client.patch(
            reverse('project_manager:project-detail', args=[project.pk]),
            {'name': 'Same', 'description': 'Updated'}, format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_another_users_project_cannot_be_changed(self):
        theirs = Project.objects.create(user=self.other, name='Theirs')
        calls = [
            ('get', 'project-detail', None),
            ('patch', 'project-detail', {'name': 'Hijacked'}),
            ('delete', 'project-delete', None),
            ('get', 'project-status', None),
            ('post', 'project-initialize', None),
        ]
        for method, name, body in calls:
            with self.subTest(method=method, name=name):
                resp = getattr(self.client, method)(
                    reverse(f'project_manager:{name}', args=[theirs.pk]),
                    body, format='json',
                )
                self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        theirs.refresh_from_db()
        self.assertEqual(theirs.name, 'Theirs')
        self.assertTrue(theirs.is_active)

    @patch('apps.Imagi.ProjectManager.api.views.start_preview_warmup')
    @patch('apps.Imagi.ProjectManager.api.views.start_initial_build')
    @patch(
        'apps.Imagi.ProjectManager.api.views.ProjectCreationService.create_project'
    )
    def test_create_project(self, mock_create, mock_build, mock_warmup):
        mock_create.side_effect = _scaffolded
        resp = self.client.post(
            reverse('project_manager:project-create'),
            {'name': 'Brand New App', 'description': VALID_DESCRIPTION},
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['name'], 'Brand New App')
        project = Project.objects.get(user=self.user, name='Brand New App')
        self.assertEqual(project.description, VALID_DESCRIPTION)
        mock_create.assert_called_once()
        # Creation must hand the new project off to the initial AI build.
        mock_build.assert_called_once()
        self.assertEqual(mock_build.call_args.args[0].pk, project.pk)
        self.assertEqual(mock_build.call_args.args[1], self.user)
        # ...and start warming its preview up alongside the build, so the
        # workspace opens onto a live session once the build is done.
        mock_warmup.assert_called_once()
        self.assertEqual(mock_warmup.call_args.args[0].pk, project.pk)

    @patch(
        'apps.Imagi.ProjectManager.api.views.start_preview_warmup',
        side_effect=RuntimeError('no browser here'),
    )
    @patch(
        'apps.Imagi.ProjectManager.api.views.start_initial_build',
        side_effect=RuntimeError('agent unavailable'),
    )
    @patch(
        'apps.Imagi.ProjectManager.api.views.ProjectCreationService.create_project'
    )
    def test_create_succeeds_when_initial_build_kickoff_fails(
        self, mock_create, mock_build, mock_warmup
    ):
        mock_create.side_effect = _scaffolded
        resp = self.client.post(
            reverse('project_manager:project-create'),
            {'name': 'Resilient App', 'description': VALID_DESCRIPTION},
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

    def test_create_duplicate_name_returns_400(self):
        Project.objects.create(user=self.user, name='Taken Name')
        resp = self.client.post(
            reverse('project_manager:project-create'),
            {'name': 'Taken Name', 'description': VALID_DESCRIPTION},
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_without_description_returns_400(self):
        resp = self.client.post(
            reverse('project_manager:project-create'), {'name': 'No Description'}
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('description', resp.data)

    @patch(
        'apps.Imagi.ProjectManager.api.views.ProjectCreationService.create_project'
    )
    def test_create_failure_rolls_back_and_returns_safe_500(self, mock_create):
        # A failure during file generation must roll back the half-created
        # project and return a generic 500 (no leaked internal error string).
        mock_create.side_effect = Exception('secret path /srv/imagi/secret')
        resp = self.client.post(
            reverse('project_manager:project-create'),
            {'name': 'Rollback Me', 'description': VALID_DESCRIPTION},
        )
        self.assertEqual(resp.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertNotIn('secret path', str(resp.data))
        self.assertFalse(
            Project.objects.filter(
                user=self.user, name='Rollback Me', is_active=True
            ).exists()
        )

    def test_initialize_missing_project_returns_404(self):
        # get_project() raises NotFound; it must surface as a 404, not be
        # swallowed into a 500 by the view's outer exception handler.
        resp = self.client.post(
            reverse('project_manager:project-initialize', args=[99999])
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_detail_retrieve_own_project(self):
        project = Project.objects.create(user=self.user, name='Detail App')
        resp = self.client.get(
            reverse('project_manager:project-detail', args=[project.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['name'], 'Detail App')

    def test_detail_of_other_users_project_returns_404(self):
        project = Project.objects.create(user=self.other, name='Their App')
        resp = self.client.get(
            reverse('project_manager:project-detail', args=[project.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    @patch.object(ProjectManagementService, '_stop_project_server_and_cleanup_files')
    @patch.object(ProjectManagementService, '_delete_project_directory')
    def test_delete_project_endpoint(self, mock_dir, mock_pid):
        project = Project.objects.create(user=self.user, name='Delete Me')
        resp = self.client.delete(
            reverse('project_manager:project-delete', args=[project.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Project.objects.filter(id=project.id).exists())

    def test_delete_missing_project_returns_404(self):
        resp = self.client.delete(
            reverse('project_manager:project-delete', args=[99999])
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_status_endpoint(self):
        project = Project.objects.create(user=self.user, name='Status App')
        resp = self.client.get(
            reverse('project_manager:project-status', args=[project.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['name'], 'Status App')
        self.assertFalse(resp.data['is_initialized'])

    @patch(
        'apps.Imagi.ProjectManager.api.views.ProjectCreationService.initialize_project'
    )
    def test_initialize_endpoint(self, mock_init):
        project = Project.objects.create(user=self.user, name='Init App')

        def _mark_initialized(proj):
            proj.is_initialized = True
            proj.save()
            return {'success': True}

        mock_init.side_effect = _mark_initialized
        resp = self.client.post(
            reverse('project_manager:project-initialize', args=[project.id])
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data['success'])
        project.refresh_from_db()
        self.assertTrue(project.is_initialized)


@override_settings(PROJECTS_ROOT=_TMP_PROJECTS_ROOT)
class InitialBuildServiceTests(TransactionTestCase):
    """Tests for the initial AI build kicked off at project creation.

    A TransactionTestCase rather than a TestCase because the build fans its
    pages out across worker threads: those threads open their own database
    connections, which cannot see data still sitting in an uncommitted test
    transaction.

    Most of these cover per-page behaviour (repairs, deadlines, what does and
    does not get merged), so they pin the build to the home page alone and stay
    deterministic. The fan-out itself is covered by ParallelInitialBuildTests.
    """

    def setUp(self):
        self.user = User.objects.create_user(username='owner', password='pw123456')
        self.project = Project.objects.create(
            user=self.user, name='Beanline', description=VALID_DESCRIPTION
        )

    def test_skips_without_api_key(self):
        from apps.Imagi.ProjectManager.services import initial_build_service

        with patch(
            'apps.Imagi.Build.services.base_agent.ANTHROPIC_API_KEY', None
        ):
            started = initial_build_service.start_initial_build(self.project, self.user)
        self.assertFalse(started)
        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'pending')

    def test_marks_generating_and_spawns_thread(self):
        from apps.Imagi.ProjectManager.services import initial_build_service

        with patch(
            'apps.Imagi.Build.services.base_agent.ANTHROPIC_API_KEY', 'test-key'
        ), patch.object(initial_build_service.threading, 'Thread') as mock_thread:
            started = initial_build_service.start_initial_build(self.project, self.user)
        self.assertTrue(started)
        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'generating')
        mock_thread.assert_called_once()
        mock_thread.return_value.start.assert_called_once()

    def _run_build(self, outcomes, unresolved=(), pages=('home',)):
        """Drive a full initial build with the agent run itself stubbed out.

        Everything around the model call is real — the lead and task
        conversations, their messages, and the applied/not-applied decision
        read back off the task — so these tests exercise the actual wiring.

        Args:
            outcomes: one entry per expected run. 'accept' stands in for a run
                whose worktree merged cleanly (the real finalization sets
                review_status='accepted'), 'leave' for one that finished
                without being applied, and 'fail' for a failed run.
            unresolved: dangling imports the integrity check should report on
                an unapplied worktree, which is what triggers a repair run.
            pages: which pages the build covers. Defaults to home alone, so a
                test about repair or deadline behaviour drives one subagent and
                the run order stays deterministic.

        Returns the kwargs of every process() call made.
        """
        from apps.Imagi.ProjectManager.services import initial_build_service
        from apps.Imagi.Build.models import AgentConversation
        from apps.Imagi.Build.services.base_agent import ImagiAgentService

        calls = []
        pending = list(outcomes)

        def fake_process(_self, **kwargs):
            calls.append(kwargs)
            outcome = pending.pop(0) if pending else 'leave'
            if outcome == 'fail':
                return {'success': False, 'error': 'model error'}
            if outcome == 'accept':
                AgentConversation.objects.filter(
                    id=kwargs['conversation_id']
                ).update(review_status='accepted')
            else:
                AgentConversation.objects.filter(
                    id=kwargs['conversation_id']
                ).update(review_status='ready')
            return {'success': True, 'files_changed': []}

        builder = {**settings.IMAGI_BUILDER, 'INITIAL_BUILD_PAGES': list(pages)}
        with override_settings(IMAGI_BUILDER=builder), patch.object(
            ImagiAgentService, 'process', fake_process
        ), patch(
            'apps.Imagi.Build.services.frontend_integrity.find_unresolved_imports',
            return_value=list(unresolved),
        ), patch.object(
            initial_build_service, 'queue_auth_restyle'
        ) as self.queue_auth_restyle, patch.object(
            initial_build_service, 'queue_backend_build'
        ) as self.queue_backend_build, patch.object(
            initial_build_service, 'queue_page_wiring'
        ) as self.queue_page_wiring:
            initial_build_service._run_initial_build(self.project.pk, self.user.pk)
        return calls

    def test_applied_build_marks_completed_and_prompts_with_business_details(self):
        calls = self._run_build(['accept'])

        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'completed')
        self.assertIsNotNone(self.project.last_generated_at)

        # The prompt must carry the business name and description into the agent.
        self.assertEqual(len(calls), 1)
        prompt = calls[0]['user_input']
        self.assertIn('Beanline', prompt)
        self.assertIn('coffee roastery', prompt)

        # The run must be bounded by the initial-build turn and cost caps.
        self.assertEqual(calls[0]['cost_budget_usd'],
                         settings.IMAGI_BUILDER['INITIAL_BUILD_COST_BUDGET_USD'])
        self.assertEqual(calls[0]['max_turns'],
                         settings.IMAGI_BUILDER['INITIAL_BUILD_MAX_TURNS'])

    def test_build_runs_as_a_subagent_dispatched_from_the_main_thread(self):
        from apps.Imagi.Build.models import AgentConversation
        from apps.Imagi.Build.services.coding_agent import INITIAL_BUILD_INSTRUCTIONS

        calls = self._run_build(['accept'])

        lead = AgentConversation.objects.get(
            user=self.user, project_id=self.project.pk, kind='lead'
        )
        task = AgentConversation.objects.get(
            user=self.user, project_id=self.project.pk, kind='task'
        )
        # The build is an ordinary background task of the project's main
        # thread, so it inherits the worktree isolation and review lifecycle
        # every dispatched task has.
        self.assertEqual(task.parent_id, lead.id)
        self.assertEqual(task.title, 'Initial build — home page')
        self.assertEqual(task.system_prompt.content, INITIAL_BUILD_INSTRUCTIONS)
        self.assertEqual(calls[0]['conversation_id'], task.id)

        # The main thread opens with the founder's brief and a one-line
        # acknowledgement linking to the subagent's thread.
        messages = list(lead.messages.order_by('created_at'))
        self.assertEqual([m.role for m in messages], ['user', 'assistant'])
        self.assertIn('Beanline', messages[0].content)
        # The founder reads it as their own message, so no page brief rides in it.
        self.assertNotIn('HomeView.tsx', messages[0].content)
        self.assertNotIn('subagent', messages[1].content)
        self.assertEqual(
            messages[1].metadata['dispatched_tasks'],
            [{'conversation_id': task.id, 'title': 'Initial build — home page'}],
        )

    def test_main_thread_runs_on_the_default_model_not_the_build_model(self):
        # The pages race the clock; the main thread is where the
        # founder keeps working afterwards, so it gets the everyday default.
        from apps.Imagi.Build.models import AgentConversation

        with patch.dict(os.environ, {'OPENAI_KEY': 'sk-test'}):
            self._run_build(['accept'])

        lead = AgentConversation.objects.get(
            user=self.user, project_id=self.project.pk, kind='lead'
        )
        task = AgentConversation.objects.get(
            user=self.user, project_id=self.project.pk, kind='task'
        )
        self.assertEqual(lead.model_name, settings.IMAGI_BUILDER['DEFAULT_MODEL'])
        self.assertEqual(task.model_name, settings.IMAGI_BUILDER['INITIAL_BUILD_MODEL'])

    def test_reuses_an_existing_main_thread(self):
        from apps.Imagi.Build.models import AgentConversation
        from apps.Imagi.Build.services.base_agent import ImagiAgentService

        existing = ImagiAgentService().create_conversation(
            self.user, 'gpt-5.6-terra', project_id=self.project.pk, kind='lead'
        )
        self._run_build(['accept'])

        # A second live lead would violate the single-lead invariant.
        self.assertEqual(
            AgentConversation.objects.filter(
                user=self.user, project_id=self.project.pk, kind='lead'
            ).count(),
            1,
        )
        task = AgentConversation.objects.get(
            user=self.user, project_id=self.project.pk, kind='task'
        )
        self.assertEqual(task.parent_id, existing.id)

    def test_run_failure_marks_failed(self):
        self._run_build(['fail'])
        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'failed')

    def test_design_preferences_flow_into_prompt(self):
        self.project.design_preferences = 'Warm, earthy palette; minimal, lots of whitespace'
        self.project.save(update_fields=['design_preferences'])

        calls = self._run_build(['accept'])

        self.assertIn('Warm, earthy palette', calls[0]['user_input'])

    def test_app_details_flow_into_prompt_as_how_the_app_should_run(self):
        self.project.app_details = 'People using it: hundreds.'
        self.project.save(update_fields=['app_details'])

        calls = self._run_build(['accept'])

        prompt = calls[0]['user_input']
        self.assertIn('How the app should run', prompt)
        self.assertIn('People using it: hundreds.', prompt)

    def test_dangling_imports_trigger_a_repair_run_before_applying(self):
        # A build cut short by its cost cap can leave a page importing a
        # component it never wrote. That must not reach the project: the
        # subagent gets a repair run naming the broken references first.
        calls = self._run_build(
            ['leave', 'accept'],
            unresolved=[{
                'file': 'frontend/vuejs/src/apps/home/views/HomeView.vue',
                'import': '@/shared/components/SiteHeader.vue',
            }],
        )

        self.assertEqual(len(calls), 2)
        repair_prompt = calls[1]['user_input']
        self.assertIn('@/shared/components/SiteHeader.vue', repair_prompt)
        self.assertIn('HomeView.vue', repair_prompt)
        # Repairs run on their own tighter budget.
        self.assertEqual(calls[1]['cost_budget_usd'],
                         settings.IMAGI_BUILDER['INITIAL_BUILD_REPAIR_COST_BUDGET_USD'])
        self.assertEqual(calls[1]['max_turns'],
                         settings.IMAGI_BUILDER['INITIAL_BUILD_REPAIR_MAX_TURNS'])

        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'completed')

    def test_unrepairable_build_is_not_applied(self):
        # After the repair budget is spent the build is abandoned rather than
        # merged, so the project keeps the scaffold its preview can serve.
        attempts = settings.IMAGI_BUILDER['INITIAL_BUILD_REPAIR_ATTEMPTS']
        calls = self._run_build(
            ['leave'] * (attempts + 1),
            unresolved=[{
                'file': 'frontend/vuejs/src/apps/home/views/HomeView.vue',
                'import': '@/shared/components/SiteHeader.vue',
            }],
        )

        self.assertEqual(len(calls), attempts + 1)
        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'failed')

    def test_unapplied_build_without_dangling_imports_is_not_retried(self):
        # A merge conflict or git failure is not something another run fixes.
        calls = self._run_build(['leave'], unresolved=[])
        self.assertEqual(len(calls), 1)
        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'failed')

    def test_a_rewritten_app_router_triggers_a_repair_run(self):
        # The worst failure mode seen live: the build replaced the home app's
        # route module with its own createRouter, which compiles and builds
        # cleanly but leaves every page — including home — 404ing. It must be
        # repaired before the build can be applied.
        from apps.Imagi.ProjectManager.services import initial_build_service

        router_problem = [{
            'file': 'frontend/react/src/apps/home/router/index.tsx',
            'detail': "calls createRouter(), but an app router must only export a 'routes' array",
        }]
        with patch(
            'apps.Imagi.Build.services.frontend_integrity.find_router_contract_problems',
            return_value=router_problem,
        ):
            calls = self._run_build(['leave', 'accept'], unresolved=[])

        self.assertEqual(len(calls), 2, 'a broken app router was not repaired')
        repair_prompt = calls[1]['user_input']
        self.assertIn('router/index.ts', repair_prompt)
        self.assertIn('createRouter', repair_prompt)
        self.assertIn('export const routes', repair_prompt)
        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'completed')

    def test_a_home_page_that_dropped_its_auth_links_is_repaired(self):
        # The build compiles and looks finished, but nothing on it reaches the
        # sign-in or register pages the project already ships.
        with patch(
            'apps.Imagi.Build.services.frontend_integrity.find_auth_link_problems',
            return_value=[{'path': '/auth/register'}],
        ):
            calls = self._run_build(['leave', 'accept'], unresolved=[])

        self.assertEqual(len(calls), 2, 'a home page with no way into auth was shipped as-is')
        repair_prompt = calls[1]['user_input']
        self.assertIn('/auth/register', repair_prompt)
        self.assertIn('/auth/signin', repair_prompt)
        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'completed')

    def test_an_unrepaired_auth_link_still_ships_the_page(self):
        # Unlike a dangling import, this build loads — it is just harder to
        # sign into. A tailored page beats handing the founder the scaffold,
        # so once the repairs are spent it is merged anyway.
        from apps.Imagi.Build import api as build_api

        attempts = settings.IMAGI_BUILDER['INITIAL_BUILD_REPAIR_ATTEMPTS']
        with patch(
            'apps.Imagi.Build.services.frontend_integrity.find_auth_link_problems',
            return_value=[{'path': '/auth/register'}],
        ), patch.object(
            build_api.views, '_apply_task_worktree', return_value={'ok': True}
        ) as apply_worktree:
            calls = self._run_build(['leave'] * (attempts + 1), unresolved=[])

        self.assertEqual(len(calls), attempts + 1)
        apply_worktree.assert_called_once()
        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'completed')

    def test_a_dangling_import_alongside_it_is_still_discarded(self):
        # The soft treatment is only for the auth links. A build that does not
        # load is abandoned however it got there.
        from apps.Imagi.Build import api as build_api

        attempts = settings.IMAGI_BUILDER['INITIAL_BUILD_REPAIR_ATTEMPTS']
        with patch(
            'apps.Imagi.Build.services.frontend_integrity.find_auth_link_problems',
            return_value=[{'path': '/auth/register'}],
        ), patch.object(
            build_api.views, '_apply_task_worktree', return_value={'ok': True}
        ) as apply_worktree:
            self._run_build(
                ['leave'] * (attempts + 1),
                unresolved=[{
                    'file': 'frontend/vuejs/src/apps/home/views/HomeView.vue',
                    'import': '@/shared/components/SiteHeader.vue',
                }],
            )

        apply_worktree.assert_not_called()
        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'failed')

    def test_every_run_shares_one_wall_clock_deadline(self):
        # The founder's wait is what is being bounded, so a repair must eat
        # into the same budget as the build — not restart it. A per-run budget
        # would let one slow build plus two repairs run three times as long as
        # the configured limit.
        calls = self._run_build(
            ['leave', 'accept'],
            unresolved=[{
                'file': 'frontend/vuejs/src/apps/home/views/HomeView.vue',
                'import': '@/shared/components/SiteHeader.vue',
            }],
        )

        self.assertEqual(len(calls), 2)
        deadlines = {call['deadline_at'] for call in calls}
        self.assertEqual(len(deadlines), 1, 'each run got its own deadline')
        self.assertIsNotNone(calls[0]['deadline_at'])

    def test_deadline_is_the_configured_time_budget_away(self):
        from apps.Imagi.ProjectManager.services import initial_build_service

        with patch.object(initial_build_service.time, 'monotonic', return_value=1000.0):
            calls = self._run_build(['accept'])

        self.assertEqual(
            calls[0]['deadline_at'],
            1000.0 + settings.IMAGI_BUILDER['INITIAL_BUILD_TIME_BUDGET_S'],
        )

    def test_repair_is_skipped_when_too_little_time_remains(self):
        # Starting a repair that will be killed mid-edit tends to leave more
        # dangling references than it fixes, so a page with no time left keeps
        # its scaffold instead.
        #
        # Driven through _build_and_apply with an all-but-expired deadline
        # rather than by faking the clock: time.monotonic is module-global, so
        # patching it also feeds Django's own connection bookkeeping and the
        # scripted readings stop lining up with this code's.
        import time as real_time

        from apps.Imagi.Build.models import AgentConversation
        from apps.Imagi.ProjectManager.services import initial_build_service

        min_repair = settings.IMAGI_BUILDER['INITIAL_BUILD_MIN_REPAIR_SECONDS']
        task = AgentConversation.objects.create(
            user=self.user,
            model_name='gpt-5.6-terra',
            project_id=self.project.pk,
            mode='agent',
            title='Initial build — home page',
            kind='task',
            review_status='active',
        )

        calls = []

        class FakeService:
            def process(self, **kwargs):
                calls.append(kwargs)
                AgentConversation.objects.filter(id=task.id).update(
                    review_status='ready'
                )
                return {'success': True, 'files_changed': []}

        with patch(
            'apps.Imagi.Build.services.frontend_integrity.find_unresolved_imports',
            return_value=[{
                'file': 'frontend/vuejs/src/apps/home/views/HomeView.vue',
                'import': '@/shared/components/SiteHeader.vue',
            }],
        ):
            applied = initial_build_service._build_and_apply(
                FakeService(),
                task,
                self.user,
                self.project.pk,
                'brief',
                settings.IMAGI_BUILDER,
                deadline_at=real_time.monotonic() + (min_repair / 2),
            )

        self.assertEqual(len(calls), 1, 'a repair ran with no time budget left')
        self.assertFalse(applied)


def _wait_out_sqlite_table_locks(test):
    """Make the test database wait for a table lock instead of failing.

    The first build's page threads share the test database's in-memory
    SQLite with the main thread, and shared-cache SQLite reports a held table
    lock at once instead of waiting for it the way Postgres (or an on-disk
    SQLite) does. Each statement is retried briefly until the lock clears.
    """
    import sqlite3
    import time

    from django.db.backends.sqlite3.base import SQLiteCursorWrapper

    original = SQLiteCursorWrapper.execute

    def execute(self, query, params=None):
        for _ in range(200):
            try:
                return original(self, query, params)
            except sqlite3.OperationalError as e:
                if 'locked' not in str(e):
                    raise
                time.sleep(0.02)
        return original(self, query, params)

    waiting = patch.object(SQLiteCursorWrapper, 'execute', execute)
    waiting.start()
    test.addCleanup(waiting.stop)


class ParallelInitialBuildTests(TransactionTestCase):
    """The first build fans out across pages instead of writing just one.

    A sequential build can only produce one page inside the founder's
    half-minute wait. Dispatching a subagent per page spends that same half
    minute on all of them at once — which only works if the pages stay
    genuinely independent: one file each, one deadline for the lot, and no page
    able to take another down with it.
    """

    def setUp(self):
        _wait_out_sqlite_table_locks(self)
        self.user = User.objects.create_user(username='owner', password='pw123456')
        self.project = Project.objects.create(
            user=self.user, name='Beanline', description=VALID_DESCRIPTION
        )

    def _run(self, outcome_by_slug=None):
        """Run a full three-page build, stubbing out only the model call.

        outcome_by_slug maps a page slug to 'accept' (its worktree merged),
        'leave' (finished but unmerged) or 'fail' (the run errored); anything
        unnamed accepts. Returns the process() kwargs keyed by page slug.
        """
        from apps.Imagi.ProjectManager.services import initial_build_service
        from apps.Imagi.Build.models import AgentConversation
        from apps.Imagi.Build.services.base_agent import ImagiAgentService

        outcome_by_slug = outcome_by_slug or {}
        calls = {}

        def slug_of(conversation_id):
            title = AgentConversation.objects.get(id=conversation_id).title
            return title.rsplit('—', 1)[-1].strip().split(' ')[0]

        self.services = {}

        def fake_process(_self, **kwargs):
            slug = slug_of(kwargs['conversation_id'])
            calls.setdefault(slug, []).append(kwargs)
            self.services[slug] = (_self.model, _self.service_tier)
            outcome = outcome_by_slug.get(slug, 'accept')
            if outcome == 'written' and _self.on_page_written:
                # The page was written and checked, then its merge failed.
                _self.on_page_written(object(), 'frontend/vuejs/src/apps/home/views/HomeView.vue')
                outcome = 'leave'
            if outcome == 'fail':
                return {'success': False, 'error': 'model error'}
            AgentConversation.objects.filter(id=kwargs['conversation_id']).update(
                review_status='accepted' if outcome == 'accept' else 'ready'
            )
            return {'success': True, 'files_changed': []}

        with patch.object(ImagiAgentService, 'process', fake_process), patch(
            'apps.Imagi.Build.services.frontend_integrity.find_unresolved_imports',
            return_value=[],
        ), patch.object(
            initial_build_service, 'queue_auth_restyle'
        ) as self.queue_auth_restyle, patch.object(
            initial_build_service, 'queue_backend_build'
        ) as self.queue_backend_build, patch.object(
            initial_build_service, 'queue_page_wiring'
        ) as self.queue_page_wiring:
            initial_build_service._run_initial_build(self.project.pk, self.user.pk)
        return calls

    def test_every_page_builds_on_luna_fast(self):
        from apps.Imagi.Build.models import AgentConversation

        with patch.dict(os.environ, {'OPENAI_KEY': 'sk-test'}):
            calls = self._run()
        self.assertGreater(len(calls), 1)
        for slug in calls:
            self.assertEqual(self.services[slug], ('gpt-6-luna', 'fast'))
        tasks = AgentConversation.objects.filter(project_id=self.project.pk, kind='task')
        self.assertEqual({t.model_name for t in tasks}, {'gpt-6-luna'})

    def test_home_can_run_on_its_own_model_and_tier(self):
        builder = {**settings.IMAGI_BUILDER, 'INITIAL_BUILD_HOME_MODEL': 'gpt-6.2-sol',
                   'INITIAL_BUILD_HOME_SERVICE_TIER': 'ultrafast'}
        with patch.dict(os.environ, {'OPENAI_KEY': 'sk-test'}), self.settings(IMAGI_BUILDER=builder):
            calls = self._run()
        self.assertEqual(self.services['home'], ('gpt-6.2-sol', 'ultrafast'))
        for slug in calls:
            if slug != 'home':
                self.assertEqual(self.services[slug], ('gpt-6-luna', 'fast'))

    def test_every_page_falls_back_to_opus_without_an_openai_key(self):
        env = {k: v for k, v in os.environ.items() if k != 'OPENAI_KEY'}
        with patch.dict(os.environ, env, clear=True), self.settings(OPENAI_KEY=None):
            calls = self._run()
        for slug in calls:
            self.assertEqual(self.services[slug], ('claude-opus-5-6', None))

    def test_the_sign_in_restyle_starts_once_the_home_page_lands(self):
        self._run()
        self.queue_auth_restyle.assert_called_once_with(self.project.pk, self.user.pk)

    def test_the_first_build_is_pages_only_by_default(self):
        self.assertFalse(settings.IMAGI_BUILDER.get('INITIAL_BUILD_BACKEND', False))
        self._run()
        self.queue_backend_build.assert_not_called()
        self.queue_page_wiring.assert_not_called()
        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'completed')

    def test_the_backend_is_built_beside_the_pages_when_switched_on(self):
        builder = {**settings.IMAGI_BUILDER, 'INITIAL_BUILD_BACKEND': True}
        with self.settings(IMAGI_BUILDER=builder):
            self._run({'contact': 'fail'})

        self.queue_backend_build.assert_called_once()
        project_id, user_id, plan = self.queue_backend_build.call_args.args
        self.assertEqual((project_id, user_id), (self.project.pk, self.user.pk))
        self.assertEqual([p.slug for p in plan], ['home', 'about', 'contact'])

        self.queue_page_wiring.assert_called_once()
        project_id, user_id, backend_task, landed = self.queue_page_wiring.call_args.args
        self.assertIs(backend_task, self.queue_backend_build.return_value)
        self.assertEqual([p.slug for p in landed], ['home', 'about'])

    def test_home_asks_with_the_prompt_sent_when_create_was_clicked(self):
        from apps.Imagi.Build.services import head_start

        head_start._pending[self.project.pk] = head_start.HeadStart('The early brief', None)
        try:
            calls = self._run()
        finally:
            head_start._pending.clear()
        self.assertEqual(calls['home'][0]['user_input'], 'The early brief')

    def test_the_project_opens_when_the_home_page_is_written_not_merged(self):
        from apps.Imagi.ProjectManager.services import initial_build_service

        with patch.object(initial_build_service, '_land_page_early', return_value=True) as land:
            self._run({'home': 'written'})
        land.assert_called_once()
        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'completed')
        self.queue_auth_restyle.assert_called_once_with(self.project.pk, self.user.pk)

    def test_no_sign_in_restyle_without_a_home_page_to_match(self):
        self._run({'home': 'fail'})
        self.queue_auth_restyle.assert_not_called()

    def test_every_page_gets_its_own_subagent_and_its_own_file(self):
        from apps.Imagi.ProjectManager.services.initial_build_service import PAGE_BRIEFS

        calls = self._run()

        self.assertEqual(set(calls), {'home', 'about', 'contact'})
        # Each subagent is told to rewrite its own view and no other.
        for page in PAGE_BRIEFS:
            prompt = calls[page.slug][0]['user_input']
            self.assertIn(page.view_path, prompt)
            for other in PAGE_BRIEFS:
                if other.slug != page.slug:
                    self.assertNotIn(other.view_path, prompt)

    def test_home_races_its_own_deadline_and_each_other_page_gets_one(self):
        # The founder waits only for the home page, so its clock starts with
        # the build; the pages behind it each get their own budget, counted
        # from when they start, since they may queue behind one another.
        calls = self._run()

        home_deadline = calls['home'][0]['deadline_at']
        self.assertIsNotNone(home_deadline)
        for slug in ('about', 'contact'):
            self.assertIsNotNone(calls[slug][0]['deadline_at'])
            self.assertNotEqual(calls[slug][0]['deadline_at'], home_deadline)

    def test_every_page_is_dispatched_from_the_one_main_thread(self):
        from apps.Imagi.Build.models import AgentConversation

        self._run()

        leads = AgentConversation.objects.filter(
            user=self.user, project_id=self.project.pk, kind='lead'
        )
        self.assertEqual(leads.count(), 1)
        lead = leads.get()
        tasks = AgentConversation.objects.filter(
            user=self.user, project_id=self.project.pk, kind='task'
        )
        self.assertEqual(tasks.count(), 3)
        self.assertTrue(all(t.parent_id == lead.id for t in tasks))

        # The thread opens with the founder's brief and the home page's
        # thread, then links the threads it planned after home.
        messages = list(lead.messages.order_by('created_at'))
        self.assertEqual([m.role for m in messages], ['user', 'assistant', 'assistant'])
        self.assertIn('Beanline', messages[0].content)
        dispatched = [
            d['conversation_id']
            for m in messages[1:] for d in m.metadata['dispatched_tasks']
        ]
        self.assertEqual(sorted(dispatched), sorted(tasks.values_list('id', flat=True)))
        home = tasks.get(title__contains='home')
        self.assertEqual(
            [d['conversation_id'] for d in messages[1].metadata['dispatched_tasks']],
            [home.id],
        )

    def _run_planned(self, outcome_by_slug=None):
        from apps.Imagi.ProjectManager.services import initial_page_plan
        from apps.Imagi.ProjectManager.services.initial_build_service import PageBrief

        planned = initial_page_plan._clean([
            {'slug': 'menu', 'label': 'Menu', 'summary': 'the menu page — what we serve',
             'requirements': 'List the drinks.'},
            {'slug': 'visit-us', 'label': 'Visit', 'summary': 'the visit page — where we are',
             'requirements': 'Show the hours.'},
        ], PageBrief)
        with patch.object(initial_page_plan, 'plan_pages', return_value=planned), \
                patch.object(initial_page_plan, 'scaffold_pages') as scaffold, \
                patch.object(initial_page_plan, 'settle_unbuilt_pages') as settle:
            calls = self._run(outcome_by_slug)
        return calls, scaffold, settle

    def test_a_planned_build_routes_and_lists_every_page_up_front(self):
        calls, scaffold, settle = self._run_planned()

        self.assertEqual(set(calls), {'home', 'menu', 'visit-us'})
        _path, plan, listed = scaffold.call_args[0]
        self.assertEqual([p.slug for p in plan], ['home', 'menu', 'visit-us'])
        # The navigation names every planned page before any has landed, so
        # home's links are whole and an early click says "still generating".
        self.assertEqual([p.slug for p in listed], ['home', 'menu', 'visit-us'])
        self.assertIn("'/menu'", calls['menu'][0]['user_input'])
        self.assertIn('VisitUsView.tsx', calls['visit-us'][0]['user_input'])
        settle.assert_not_called()

    def test_a_page_that_could_not_be_built_leaves_the_navigation(self):
        _calls, _scaffold, settle = self._run_planned({'menu': 'fail'})

        _path, ready, unbuilt = settle.call_args[0]
        self.assertEqual([p.slug for p in ready], ['home', 'visit-us'])
        self.assertEqual([p.slug for p in unbuilt], ['menu'])

    def test_a_page_that_fails_does_not_stop_its_siblings(self):
        # Pages stand alone: one agent erroring out must not cost the founder
        # the other two, and the build still counts as completed.
        calls = self._run({'about': 'fail'})

        self.assertEqual(set(calls), {'home', 'about', 'contact'})
        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'completed')

    def test_a_page_left_unmerged_does_not_stop_its_siblings(self):
        calls = self._run({'contact': 'leave'})

        self.assertEqual(set(calls), {'home', 'about', 'contact'})
        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'completed')

    def test_the_project_opens_once_the_home_page_lands(self):
        # The founder starts on the home page, so the project opens the moment
        # it merges; the other pages keep building behind it. The early open
        # re-syncs the files first, so the other pages wait for that re-sync
        # and report whether it came while they were still running.
        import threading
        from apps.Imagi.Build.models import AgentConversation
        from apps.Imagi.Build.services.base_agent import ImagiAgentService
        from apps.Imagi.ProjectManager.services import initial_build_service

        home_opened = threading.Event()
        seen = {}

        def fake_process(_self, **kwargs):
            # The page is read from its brief, not the database: a waiting
            # page must hold no database lock the home page's merge needs.
            slug = next(
                name for name, view in (
                    ('home', 'HomeView.tsx'), ('about', 'AboutView.tsx'),
                    ('contact', 'ContactView.tsx'),
                ) if view in kwargs['user_input']
            )
            if slug != 'home':
                seen[slug] = home_opened.wait(timeout=20)
            AgentConversation.objects.filter(id=kwargs['conversation_id']).update(
                review_status='accepted'
            )
            return {'success': True, 'files_changed': []}

        with patch.object(ImagiAgentService, 'process', fake_process), patch(
            'apps.Imagi.Build.services.frontend_integrity.find_unresolved_imports',
            return_value=[],
        ), patch.object(
            initial_build_service, '_resync_project_files',
            side_effect=lambda _pk: home_opened.set(),
        ), patch.object(initial_build_service, 'queue_auth_restyle'), patch.object(
            initial_build_service, 'queue_backend_build'
        ), patch.object(initial_build_service, 'queue_page_wiring'):
            initial_build_service._run_initial_build(self.project.pk, self.user.pk)

        self.assertEqual(seen, {'about': True, 'contact': True})
        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'completed')

    def test_the_build_fails_only_when_no_page_lands(self):
        self._run({'home': 'fail', 'about': 'fail', 'contact': 'fail'})

        self.project.refresh_from_db()
        self.assertEqual(self.project.generation_status, 'failed')

    def test_the_page_set_is_configurable(self):
        from apps.Imagi.ProjectManager.services import initial_build_service

        builder = {**settings.IMAGI_BUILDER, 'INITIAL_BUILD_PAGES': ['home', 'contact']}
        with override_settings(IMAGI_BUILDER=builder):
            calls = self._run()
        self.assertEqual(set(calls), {'home', 'contact'})

    def test_an_unknown_page_never_leaves_the_build_with_nothing_to_do(self):
        from apps.Imagi.ProjectManager.services.initial_build_service import (
            _pages_to_build,
        )

        pages = _pages_to_build({'INITIAL_BUILD_PAGES': ['nonsense']})
        self.assertEqual([p.slug for p in pages], ['home'])


class ConcurrentWorktreeSetupTests(TransactionTestCase):
    """Several subagents claiming worktrees on a brand-new project at once.

    Seen live: all three of a first build's pages reached `git init` on the
    same fresh directory together and two died with "Failed to initialize git
    repository". The repo lock could not cover it because it keyed on '.git',
    which does not exist yet at exactly that moment.
    """

    def setUp(self):
        self.project_dir = tempfile.mkdtemp(prefix='imagi_concurrent_git_')
        with open(os.path.join(self.project_dir, 'seed.txt'), 'w') as f:
            f.write('scaffold\n')

    def tearDown(self):
        shutil.rmtree(self.project_dir, ignore_errors=True)

    def test_the_repo_lock_covers_creating_the_repo(self):
        from apps.Imagi.Build.services.version_control_service import (
            canonical_repo_lock,
        )

        # A directory with no repo in it must still be lockable, or the one
        # moment that needs serializing most is the one moment left unguarded.
        holder_entered = threading.Event()
        second_acquired = threading.Event()

        def hold():
            with canonical_repo_lock(self.project_dir):
                holder_entered.set()
                second_acquired.wait(timeout=0.5)

        def contend():
            with canonical_repo_lock(self.project_dir):
                second_acquired.set()

        holder = threading.Thread(target=hold)
        holder.start()
        self.assertTrue(holder_entered.wait(timeout=5))
        contender = threading.Thread(target=contend)
        contender.start()
        # The contender must NOT get in while the holder has it.
        self.assertFalse(
            second_acquired.wait(timeout=0.2),
            'the lock let a second holder in on a repo-less project directory',
        )
        holder.join(timeout=5)
        contender.join(timeout=5)
        self.assertTrue(second_acquired.is_set())

    def test_parallel_worktree_creation_on_a_fresh_project_all_succeed(self):
        from apps.Imagi.Build.services.version_control_service import (
            VersionControlService,
        )

        results = {}

        def make(conversation_id):
            results[conversation_id] = VersionControlService().create_task_worktree(
                self.project_dir, conversation_id
            )

        threads = [
            threading.Thread(target=make, args=(cid,)) for cid in (901, 902, 903)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=60)

        self.assertEqual(len(results), 3)
        for cid, result in results.items():
            self.assertTrue(
                result.get('success'),
                f'worktree {cid} failed: {result.get("message")}',
            )
            self.assertTrue(os.path.isdir(result['worktree_path']))


@override_settings(PROJECTS_ROOT=_TMP_PROJECTS_ROOT)
class ScaffoldWiringTests(TestCase):
    """Full-scaffold integration test: run the real ProjectCreationService
    (npm install mocked out) and verify the generated project is wired so the
    prebuilt home and auth apps actually work.

    This is the regression net for the initial-build starting point: the
    frontend's auth pages call /api/v1/auth/..., which requires the auth app
    to be registered (with its non-conflicting 'user_auth' label), authtoken
    to be installed, and the API urls to be mounted.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from apps.Imagi.ProjectManager.services.project_creation_service import (
            ProjectCreationService,
        )

        cls.user = User.objects.create_user(username='scaffolder', password='pw123456')
        cls.project = Project.objects.create(
            user=cls.user, name='Wiring Check', description=VALID_DESCRIPTION
        )
        with patch.object(ProjectCreationService, '_install_frontend_dependencies'):
            cls.project = ProjectCreationService(cls.user).create_project(cls.project)
        cls.backend_root = os.path.join(cls.project.project_path, 'backend', 'django')

    @classmethod
    def _read(cls, *parts):
        with open(os.path.join(*parts), 'r', encoding='utf-8') as f:
            return f.read()

    def _settings_src(self):
        for entry in os.listdir(self.backend_root):
            candidate = os.path.join(self.backend_root, entry, 'settings.py')
            if os.path.isfile(candidate):
                return self._read(candidate), os.path.join(self.backend_root, entry)
        self.fail('No Django settings.py found in scaffolded backend')

    def test_auth_api_is_mounted_under_api_v1(self):
        api_v1 = self._read(self.backend_root, 'api', 'v1', 'url.py')
        self.assertIn("path('auth/', include('apps.auth.api.urls'))", api_v1)

    def test_home_urls_are_mounted_exactly_once(self):
        _, project_dir = self._settings_src()
        urls_src = self._read(project_dir, 'urls.py')
        self.assertEqual(
            urls_src.count("include('apps.home.urls')"), 1,
            'home urls must be registered exactly once (idempotent registration)',
        )

    def test_a_freshly_scaffolded_project_passes_the_auth_link_check(self):
        # The check gates the first build's merge, so a false positive on a
        # clean project would block every build there is.
        from apps.Imagi.Build.services.frontend_integrity import (
            find_auth_link_problems,
        )

        self.assertEqual(find_auth_link_problems(self.project.project_path), [])

    def test_every_first_build_page_is_scaffolded_and_routed(self):
        # Each page subagent rewrites one already-routed view. If the scaffold
        # were missing, the agent would have to create its own route file too —
        # two files, and a run cut off between them leaves a dangling import
        # that discards the page.
        from apps.Imagi.ProjectManager.services.initial_build_service import (
            PAGE_BRIEFS,
        )

        for page in PAGE_BRIEFS:
            view = os.path.join(self.project.project_path, page.view_path)
            self.assertTrue(
                os.path.isfile(view), f'{page.slug} view missing: {page.view_path}'
            )
            app_dir = os.path.dirname(os.path.dirname(view))
            router = self._read(app_dir, 'router', 'index.tsx')
            self.assertIn(f"path: '{page.route}'", router)
            self.assertRegex(router, r'export (const routes|\{ routes \})')

    def test_public_pages_all_live_in_the_home_app(self):
        # home, about and contact are one thing — the marketing front of the
        # business, sharing a header, a footer and the navigation between them.
        # An app apiece also read as three one-page folders in the workspace's
        # page menu, which is what the folder/page nameplate now shows.
        views = os.path.join(
            self.project.project_path,
            'frontend', 'react', 'src', 'apps', 'home', 'views',
        )
        for view in ('HomeView.tsx', 'AboutView.tsx', 'ContactView.tsx'):
            self.assertTrue(os.path.isfile(os.path.join(views, view)), view)

        frontend_apps = os.path.join(
            self.project.project_path, 'frontend', 'react', 'src', 'apps'
        )
        for app in ('about', 'contact'):
            self.assertFalse(os.path.isdir(os.path.join(frontend_apps, app)))
            # And no Django app either: these pages serve no data, so one
            # would add INSTALLED_APPS entries and migrations for nothing.
            self.assertFalse(os.path.isdir(os.path.join(
                self.backend_root, 'apps', app
            )))

    def _manage(self, *args):
        """Run the generated project's manage.py, as its developer would."""
        import subprocess
        import sys

        env = {k: v for k, v in os.environ.items() if k != 'DJANGO_SETTINGS_MODULE'}
        return subprocess.run(
            [sys.executable, 'manage.py', *args],
            cwd=self.backend_root, env=env, capture_output=True, text=True,
            timeout=600,
        )

    def test_the_prebuilt_auth_passes_its_own_tests_in_a_generated_project(self):
        # The end-to-end check that the template is not just text that looks
        # right: the generated project boots, and the auth app's own suite
        # (signin, register, logout, CSRF, lockout, rate limits) passes in it.
        # No label: run exactly what the founder's own `manage.py test` runs.
        result = self._manage('test', '--noinput')
        self.assertEqual(
            result.returncode, 0,
            f"generated project's auth tests failed:\n{result.stdout}\n{result.stderr}",
        )
        self.assertIn('OK', result.stderr)
        self.assertNotIn('Ran 0 tests', result.stderr)

    def test_a_freshly_scaffolded_project_passes_the_merge_gates(self):
        # Every first-build merge runs these on the whole tree, so an import
        # in the prebuilt auth the checker cannot resolve would block them all.
        from apps.Imagi.Build.services.frontend_integrity import (
            find_router_contract_problems,
            find_unresolved_imports,
        )

        self.assertEqual(find_unresolved_imports(self.project.project_path), [])
        self.assertEqual(find_router_contract_problems(self.project.project_path), [])

    def test_generated_settings_name_the_auth_rate_limits(self):
        settings_src, _ = self._settings_src()
        self.assertIn("'auth_signin'", settings_src)
        self.assertIn("'auth_register'", settings_src)

    def test_dev_proxy_keeps_the_host_so_csrf_origin_checks_pass(self):
        # The sign-in and register endpoints enforce CSRF, and Django compares
        # a POST's Origin with the Host it receives. Rewriting Host to the
        # backend's port would fail every sign-in in the preview.
        vite = self._read(self.project.project_path, 'frontend', 'react', 'vite.config.ts')
        self.assertIn('changeOrigin: false', vite)
        self.assertNotIn('changeOrigin: true', vite)

    def test_a_new_project_is_a_react_and_django_app(self):
        # Every new project gets the React frontend; frontend/vuejs is only
        # in projects made before the switch.
        frontend = os.path.join(self.project.project_path, 'frontend')
        self.assertEqual(os.listdir(frontend), ['react'])
        package = json.loads(self._read(frontend, 'react', 'package.json'))
        self.assertIn('react', package['dependencies'])
        self.assertIn('react-router', package['dependencies'])
        self.assertNotIn('vue', package['dependencies'])
        vite = self._read(frontend, 'react', 'vite.config.ts')
        self.assertIn('@vitejs/plugin-react', vite)
        self.assertIn('src="/src/main.tsx"', self._read(frontend, 'react', 'index.html'))
        self.assertIn('frontend/react', self._read(self.project.project_path, 'start-dev.sh'))
        self.assertIn('React', self._read(self.project.project_path, 'README.md'))

    def test_the_auth_pages_carry_the_business_name(self):
        brand = self._read(
            self.project.project_path,
            'frontend', 'react', 'src', 'apps', 'auth', 'brand.ts',
        )
        self.assertIn('"Wiring Check"', brand)
        self.assertNotIn('__BUSINESS_NAME__', brand)

    def test_scaffolded_files_are_mirrored_to_database(self):
        # Disk is the source of truth; the DB mirror should hold the same
        # files for debugging and rehydration.
        paths = set(self.project.files.values_list('path', flat=True))
        self.assertIn('backend/django/apps/auth/api/urls.py', paths)
        self.assertIn('frontend/react/src/apps/home/views/HomeView.tsx', paths)


class ProjectNameValidationTests(APITestCase):
    """A project name must never be usable as a filesystem path fragment.

    The preview services key their sidecar files on the project id now, so a
    crafted name no longer escapes anything; this keeps one out of the database
    in the first place, and out of the log lines and directory basenames the
    name still reaches.
    """

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='namer', email='namer@example.com', password='correct-horse-9'
        )
        self.client.force_authenticate(user=self.user)

    def _create(self, name):
        return self.client.post(
            reverse('project_manager:project-create'),
            {'name': name, 'description': 'A shop that sells useful things online.'},
            format='json',
        )

    def test_traversal_name_is_rejected_on_create(self):
        resp = self._create('../9/Their Shop')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('name', resp.data)

    def test_absolute_name_is_rejected_on_create(self):
        resp = self._create('/etc/cron.d/x')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_backslash_name_is_rejected_on_create(self):
        resp = self._create(r'..\9\Their Shop')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_control_character_name_is_rejected_on_create(self):
        resp = self._create('Shop\x00evil')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_ordinary_name_is_accepted(self):
        with patch('apps.Imagi.ProjectManager.api.views.ProjectCreationService'), \
                patch('apps.Imagi.ProjectManager.api.views.start_initial_build'), \
                patch('apps.Imagi.ProjectManager.api.views.start_preview_warmup'):
            resp = self._create('My Corner Shop')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

    def test_rename_to_a_traversal_name_is_rejected(self):
        # The update path is the one an attacker actually uses: create a
        # normal project, then PATCH the name.
        with patch('apps.Imagi.ProjectManager.api.views.ProjectCreationService'), \
                patch('apps.Imagi.ProjectManager.api.views.start_initial_build'), \
                patch('apps.Imagi.ProjectManager.api.views.start_preview_warmup'):
            created = self._create('My Corner Shop')
        project_id = created.data['id']

        resp = self.client.patch(
            reverse('project_manager:project-detail', kwargs={'pk': project_id}),
            {'name': '../9/Their Shop'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)


@override_settings(PROJECTS_ROOT=_TMP_PROJECTS_ROOT)
@patch('apps.Imagi.ProjectManager.api.views.start_preview_warmup')
@patch('apps.Imagi.ProjectManager.api.views.start_initial_build')
@patch(
    'apps.Imagi.ProjectManager.api.views.ProjectCreationService.create_project',
    side_effect=_scaffolded,
)
class ProjectLimitTests(APITestCase):
    """Free's weekly allowance is its only limit; project limits stay possible.

    No plan caps projects today, but the enforcement in ProjectCreateView is
    kept, so a limit added to a plan in services/plans.py takes effect.
    """

    def setUp(self):
        self.user = User.objects.create_user(username='owner', password='pw123456')
        self.client.force_authenticate(user=self.user)

    def _create(self, name):
        return self.client.post(
            reverse('project_manager:project-create'),
            {'name': name, 'description': VALID_DESCRIPTION},
        )

    def test_free_plan_has_no_project_limit(self, *_):
        for name in ('Shop One', 'Shop Two', 'Shop Three'):
            self.assertEqual(self._create(name).status_code, status.HTTP_201_CREATED)

    def test_a_plan_project_limit_is_still_enforced(self, _create, mock_build, _warmup):
        from apps.Payments.services.plans import PLANS

        with patch.dict(PLANS['free'], {'max_active_projects': 1}):
            self.assertEqual(self._create('First Shop').status_code, status.HTTP_201_CREATED)
            resp = self._create('Second Shop')

        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(resp.data['code'], 'project_limit')
        self.assertIn('Free plan includes one project', resp.data['error'])
        self.assertFalse(Project.objects.filter(name='Second Shop').exists())
        # Refused before any build work starts (and before it is metered).
        self.assertEqual(mock_build.call_count, 1)

    def test_creating_is_refused_once_the_weekly_allowance_is_spent(
        self, _create, mock_build, _warmup
    ):
        # Creating a project starts a metered build, so it shares the cap.
        from apps.Payments.services.plans import PLANS
        from apps.Payments.services.usage_service import record_usage

        record_usage(self.user, 'gpt-5.6-terra', 1_000, 0, cost_usd=PLANS['free']['weekly_usd'])

        resp = self._create('Shop One')

        self.assertEqual(resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(resp.data['error'], 'usage_limit_exceeded')
        self.assertFalse(Project.objects.filter(name='Shop One').exists())
        mock_build.assert_not_called()


class FounderBriefTests(SimpleTestCase):
    """The lead thread's opening message reads as the founder's own words."""

    def test_carries_how_the_app_should_run_between_description_and_design(self):
        from apps.Imagi.ProjectManager.services.initial_build_service import build_founder_brief

        brief = build_founder_brief(
            'Harbor Yoga',
            'A boutique yoga studio.',
            'Calm, lots of whitespace',
            app_details='People using it: hundreds.',
        )
        self.assertIn('How the app should run:\nPeople using it: hundreds.', brief)
        self.assertLess(brief.index('What it does'), brief.index('How the app should run'))
        self.assertLess(brief.index('How the app should run'), brief.index('Design & style'))

    def test_leaves_the_section_out_when_blank(self):
        from apps.Imagi.ProjectManager.services.initial_build_service import build_founder_brief

        self.assertNotIn('How the app should run', build_founder_brief('Harbor Yoga', 'A boutique yoga studio.'))


class InitialPagePlanTests(SimpleTestCase):
    """The first build's page plan and the scaffold it is routed in."""

    def _clean(self, raw):
        from apps.Imagi.ProjectManager.services import initial_page_plan
        from apps.Imagi.ProjectManager.services.initial_build_service import PageBrief
        return initial_page_plan._clean(raw, PageBrief)

    def _raw(self, slug, **extra):
        return {'slug': slug, 'label': slug.title(), 'summary': f'the {slug} page',
                'requirements': 'Say what it is.', **extra}

    def test_unusable_reserved_and_repeated_pages_are_dropped(self):
        pages = self._clean([
            self._raw('menu'), self._raw('Menu'), self._raw('register'),
            self._raw('pricing'), self._raw('home'), self._raw('Our Story'),
            self._raw('9lives'), {'slug': 'x'}, 'nonsense',
            self._raw('blank', requirements=''),
        ])
        self.assertEqual([p.slug for p in pages], ['menu', 'our-story'])
        self.assertEqual(pages[1].view_path, 'frontend/react/src/apps/home/views/OurStoryView.tsx')
        self.assertEqual(pages[1].route, '/our-story')
        # Only home carries the sign-in wiring.
        self.assertIn('do not import the auth store', pages[0].requirements)

    def test_the_build_never_exceeds_twenty_pages(self):
        from apps.Imagi.ProjectManager.services.initial_page_plan import MAX_PAGES
        pages = self._clean([self._raw(f'page-{i}') for i in range(40)])
        self.assertEqual(len(pages), MAX_PAGES - 1)  # plus home

    def test_no_key_means_the_fixed_fallback(self):
        from apps.Imagi.ProjectManager.services import initial_page_plan
        with patch('apps.Imagi.Build.services.base_agent.ANTHROPIC_API_KEY', None):
            self.assertIsNone(initial_page_plan.plan_pages('Beanline', 'Coffee'))

    def test_the_plan_is_read_from_a_structured_answer(self):
        from types import SimpleNamespace
        from apps.Imagi.ProjectManager.services import initial_page_plan
        from apps.Imagi.ProjectManager.services.initial_build_service import PageBrief

        answer = SimpleNamespace(
            stop_reason='end_turn',
            content=[SimpleNamespace(type='text', text=json.dumps({'pages': [self._raw('menu')]}))],
        )
        client = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: (
            self.assertEqual(kw['output_config']['format']['type'], 'json_schema') or answer
        )))
        with patch('apps.Imagi.Build.services.base_agent.ANTHROPIC_API_KEY', 'k'), \
                patch('anthropic.Anthropic', return_value=client):
            pages = initial_page_plan.plan_pages('Beanline', 'Coffee', page_brief_cls=PageBrief)
        self.assertEqual([p.slug for p in pages], ['menu'])

    def test_an_answer_that_broke_the_schema_is_not_used(self):
        from types import SimpleNamespace
        from apps.Imagi.ProjectManager.services import initial_page_plan
        from apps.Imagi.ProjectManager.services.initial_build_service import PageBrief

        # Claude 5.6 ends such an answer normally, with this stop reason; its
        # text can still parse.
        answer = SimpleNamespace(
            stop_reason='schema_enforcement_failed',
            content=[SimpleNamespace(type='text', text=json.dumps({'pages': [self._raw('menu')]}))],
        )
        client = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: answer))
        with patch('apps.Imagi.Build.services.base_agent.ANTHROPIC_API_KEY', 'k'), \
                patch('anthropic.Anthropic', return_value=client):
            self.assertIsNone(
                initial_page_plan.plan_pages('Beanline', 'Coffee', page_brief_cls=PageBrief)
            )

    def test_the_planning_call_is_metered(self):
        from types import SimpleNamespace
        from apps.Imagi.ProjectManager.services import initial_page_plan
        from apps.Imagi.ProjectManager.services.initial_build_service import PageBrief

        usage = SimpleNamespace(input_tokens=1200, output_tokens=800)
        answer = SimpleNamespace(
            stop_reason='end_turn', usage=usage,
            content=[SimpleNamespace(type='text', text=json.dumps({'pages': [self._raw('menu')]}))],
        )
        client = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: answer))
        metered = []
        with patch('apps.Imagi.Build.services.base_agent.ANTHROPIC_API_KEY', 'k'), \
                patch('anthropic.Anthropic', return_value=client):
            initial_page_plan.plan_pages(
                'Beanline', 'Coffee', page_brief_cls=PageBrief,
                meter=lambda model, u: metered.append((model, u)),
            )
        self.assertEqual(metered, [('claude-sonnet-5-6', usage)])

    def test_scaffold_routes_every_page_and_lists_the_ones_given(self):
        import subprocess
        from apps.Imagi.ProjectManager.services import initial_page_plan
        from apps.Imagi.ProjectManager.services.initial_build_service import PAGE_BRIEFS
        from apps.Imagi.Build.services.frontend_integrity import (
            find_router_contract_problems,
            find_unresolved_imports,
        )

        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        views = os.path.join(root, initial_page_plan.HOME_APP, 'views')
        os.makedirs(views)
        for name in ('HomeView', 'AboutView', 'ContactView'):
            with open(os.path.join(views, f'{name}.tsx'), 'w') as f:
                f.write(f'export default function {name}() {{ return <div /> }}\n')
        layouts = os.path.join(root, initial_page_plan.HOME_APP, 'layouts')
        os.makedirs(layouts)
        with open(os.path.join(layouts, 'SiteLayout.tsx'), 'w') as f:
            f.write("import { Outlet } from 'react-router'\nexport default function SiteLayout() { return <Outlet /> }\n")
        subprocess.run(['git', 'init', '-q'], cwd=root, check=True)
        subprocess.run(['git', '-c', 'user.email=t@t', '-c', 'user.name=t', 'commit',
                        '--allow-empty', '-qm', 'init'], cwd=root, check=True)

        home = PAGE_BRIEFS[0]
        plan = [home] + self._clean([self._raw('menu'), self._raw('visit-us')])
        self.assertTrue(initial_page_plan.scaffold_pages(root, plan, [home]))

        router = open(os.path.join(root, initial_page_plan.ROUTER_PATH)).read()
        # Every page nests under the shared layout.
        self.assertIn("element: <SiteLayout />", router)
        for page in plan:
            self.assertIn(f'path: "{page.route}"', router)
            self.assertTrue(os.path.isfile(os.path.join(root, page.view_path)))
        # Scaffold pages the plan left out are gone, not left unrouted.
        self.assertFalse(os.path.exists(os.path.join(views, 'AboutView.tsx')))
        nav = open(os.path.join(root, initial_page_plan.SITE_PAGES_PATH)).read()
        self.assertIn('"/"', nav)
        self.assertNotIn('/menu', nav)
        self.assertEqual(find_unresolved_imports(root), [])
        self.assertEqual(find_router_contract_problems(root), [])

        # A page still being built says so, and swaps itself out once real.
        menu_view = open(os.path.join(root, plan[1].view_path)).read()
        self.assertIn('still being generated', menu_view)
        self.assertIn(initial_page_plan.PLACEHOLDER_MARKER, menu_view)

        initial_page_plan.publish_ready_pages(root, [home, plan[1]])
        nav = open(os.path.join(root, initial_page_plan.SITE_PAGES_PATH)).read()
        self.assertIn('{ path: "/menu", label: "Menu" }', nav)

        # A page that never got built leaves the navigation and stops saying
        # it is on its way.
        initial_page_plan.settle_unbuilt_pages(root, [home, plan[1]], [plan[2]])
        nav = open(os.path.join(root, initial_page_plan.SITE_PAGES_PATH)).read()
        self.assertNotIn('/visit-us', nav)
        visit_view = open(os.path.join(root, plan[2].view_path)).read()
        self.assertNotIn(initial_page_plan.PLACEHOLDER_MARKER, visit_view)
        self.assertIn("isn't built yet", visit_view)
        status = subprocess.run(['git', 'status', '--porcelain'], cwd=root,
                                capture_output=True, text=True).stdout
        self.assertEqual(status, '', 'scaffold changes are committed')


class PageBriefCarriesItsFileTests(SimpleTestCase):
    def test_the_brief_hands_over_the_page_as_it_stands(self):
        # So the thread can write straight away instead of reading it first.
        from apps.Imagi.ProjectManager.services.initial_build_service import (
            PAGE_BRIEFS,
            build_initial_prompt,
        )

        prompt = build_initial_prompt(
            'Beanline', 'Coffee', page=PAGE_BRIEFS[0], current_view='<template><p>Hi</p></template>',
        )
        self.assertIn('no need to read it', prompt)
        self.assertIn('<template><p>Hi</p></template>', prompt)
        self.assertNotIn('no need to read it', build_initial_prompt('Beanline', 'Coffee'))

    def test_the_brief_leaves_the_header_to_the_shared_layout(self):
        from apps.Imagi.Build.services.coding_agent import INITIAL_BUILD_INSTRUCTIONS
        from apps.Imagi.ProjectManager.services.initial_build_service import PAGE_BRIEFS

        self.assertIn('shared layout', INITIAL_BUILD_INSTRUCTIONS)
        self.assertIn('var(--site-accent)', INITIAL_BUILD_INSTRUCTIONS)
        for page in PAGE_BRIEFS:
            self.assertNotIn('a header', page.requirements)


class QuickHomeTests(TransactionTestCase):
    """The quick home page goes up while the full one is written, and only
    over the untouched scaffold."""

    COPY = {
        'headline': 'Clean clothes, no trip', 'subheadline': 'We pick up and drop off.',
        'cta_label': 'Book a pickup', 'accent': '#0e7490', 'background': 'not a colour',
        'features_title': 'Why us', 'features': [{'title': 'Fast', 'body': 'Two days.'}] * 3,
        'steps_title': 'How it works', 'steps': [{'title': 'Book', 'body': 'Pick a time.'}] * 3,
        'closing_headline': 'Ready?', 'closing_body': 'Start today.',
    }

    def setUp(self):
        import tempfile
        from apps.Imagi.Build.services.codegen.prebuilt_apps.home import THEME_CSS
        from apps.Imagi.Build.services.codegen.prebuilt_apps.home_react import HOME_VIEW_TSX

        _wait_out_sqlite_table_locks(self)
        self.user = User.objects.create_user(username='owner', password='pw123456')
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        src = os.path.join(self.root, 'frontend', 'react', 'src', 'apps')
        os.makedirs(os.path.join(src, 'auth'))
        os.makedirs(os.path.join(src, 'home', 'views'))
        self.view = os.path.join(src, 'home', 'views', 'HomeView.tsx')
        with open(self.view, 'w') as f:
            f.write(HOME_VIEW_TSX)
        os.makedirs(os.path.join(src, 'home', 'styles'))
        self.theme = os.path.join(src, 'home', 'styles', 'theme.css')
        with open(self.theme, 'w') as f:
            f.write(THEME_CSS)
        self.project = Project.objects.create(
            user=self.user, name='Puddle Lane', description=VALID_DESCRIPTION,
            project_path=self.root, generation_status='generating',
        )
        from apps.Imagi.ProjectManager.services import initial_build_service, quick_home
        self.ibs = initial_build_service
        self.copy = quick_home.QuickCopy()
        self.copy.hero.set_result({k: self.COPY[k] for k in quick_home.HERO_FIELDS})
        self.copy.full.set_result(dict(self.COPY))
        self.ibs._quick_copy[self.project.pk] = self.copy

    def _land(self, home_landed=None):
        landed = {}
        self.ibs._land_quick_home(
            self.project.pk, self.project.name, self.root, home_landed or {}, landed,
        )
        self.project.refresh_from_db()
        return landed

    def test_it_goes_up_over_the_scaffold_and_opens_the_project(self):
        from apps.Imagi.Build.services.frontend_integrity import find_auth_link_problems
        from apps.Imagi.ProjectManager.services.quick_home import QUICK_HOME_MARKER

        self.assertIn('quick', self._land())
        with open(self.view) as f:
            page = f.read()
        self.assertIn('Clean clothes, no trip', page)
        self.assertIn(QUICK_HOME_MARKER, page)
        self.assertEqual(self.project.generation_status, 'completed')
        # The shared theme takes the business's colours; a colour that isn't
        # one falls back to the default.
        with open(self.theme) as f:
            theme = f.read()
        self.assertIn('--site-accent: #0e7490;', theme)
        self.assertIn('--site-bg: #f8fafc;', theme)

    def test_it_stays_down_once_the_full_page_is_there(self):
        with open(self.view, 'w') as f:
            f.write('export default function HomeView() { return <p>The full page</p> }')
        self.assertEqual(self._land(), {})
        with open(self.view) as f:
            self.assertIn('The full page', f.read())
        self.assertEqual(self.project.generation_status, 'generating')

    def test_it_stays_down_when_the_full_page_already_opened_the_project(self):
        self.assertEqual(self._land({'at': 1.0}), {})

    def test_the_hero_goes_up_first_and_the_rest_follows(self):
        from concurrent.futures import Future
        from apps.Imagi.ProjectManager.services import quick_home

        self.copy.full = Future()
        self.copy.full.set_exception(RuntimeError('stream cut off'))
        self.assertIn('quick', self._land())
        with open(self.view) as f:
            page = f.read()
        # The hero alone still opens the project.
        self.assertIn('Clean clothes, no trip', page)
        self.assertNotIn('Why us', page)
        self.assertEqual(self.project.generation_status, 'completed')

        # With the rest in, the page has every section.
        self.copy = quick_home.QuickCopy()
        self.copy.hero.set_result({'headline': 'Clean clothes, no trip'})
        self.copy.full.set_result(dict(self.COPY))
        self.ibs._quick_copy[self.project.pk] = self.copy
        with open(self.view, 'w') as f:
            from apps.Imagi.Build.services.codegen.prebuilt_apps.home_react import HOME_VIEW_TSX
            f.write(HOME_VIEW_TSX)
        self._land()
        with open(self.view) as f:
            self.assertIn('Why us', f.read())

    def test_the_words_stream_in_hero_first(self):
        import json
        from types import SimpleNamespace
        from apps.Imagi.ProjectManager.services import quick_home

        answer = json.dumps(dict(self.COPY, headline='Clean "clothes", no trip'))
        cut = answer.index('"features_title"')
        events = [
            SimpleNamespace(type='response.output_text.delta', delta=answer[:20]),
            SimpleNamespace(type='response.output_text.delta', delta=answer[20:cut]),
            SimpleNamespace(type='response.output_text.delta', delta=answer[cut:]),
            SimpleNamespace(type='response.completed', response=SimpleNamespace(usage='usage')),
        ]
        import threading
        heroes, asked, box = [], threading.Event(), []

        def stream(**kwargs):
            self.assertTrue(kwargs['stream'])
            asked.wait(5)
            for event in events:
                yield event
                if hasattr(event, 'delta'):
                    heroes.append(box[0].hero.done())

        client = mock.Mock()
        client.responses.create.side_effect = stream
        metered = []
        with mock.patch('openai.OpenAI', return_value=client), \
                mock.patch('apps.Imagi.Build.services.api_keys.read_api_key', return_value='k'):
            copy = quick_home.request_copy(
                'gpt-6.2-sol', 'ultrafast', 'Puddle Lane', 'Laundry',
                meter=lambda *args: metered.append(args),
            )
            box.append(copy)
            asked.set()
            full = copy.full.result(timeout=5)
        # The hero was ready before the features had streamed in.
        self.assertEqual(heroes, [False, True, True])
        self.assertEqual(copy.hero.result()['headline'], 'Clean "clothes", no trip')
        self.assertNotIn('features', copy.hero.result())
        self.assertEqual(full['features_title'], 'Why us')
        self.assertEqual(metered, [('gpt-6.2-sol', 'ultrafast', 'usage')])

    def test_a_failed_request_fails_both_futures(self):
        from apps.Imagi.ProjectManager.services import quick_home

        client = mock.Mock()
        client.responses.create.side_effect = RuntimeError('down')
        with mock.patch('openai.OpenAI', return_value=client), \
                mock.patch('apps.Imagi.Build.services.api_keys.read_api_key', return_value='k'):
            copy = quick_home.request_copy('gpt-6.2-sol', 'ultrafast', 'Puddle Lane', 'Laundry')
            for future in (copy.hero, copy.full):
                with self.assertRaises(RuntimeError):
                    future.result(timeout=5)


class StarterPagesFitAnyScreenTests(SimpleTestCase):
    """The pages a new project starts from fit a phone or a tablet's preview
    pane: the header folds into a menu instead of running off the side."""

    def test_the_shared_header_folds_its_links_into_a_menu(self):
        from apps.Imagi.Build.services.codegen.prebuilt_apps.home_react import SITE_LAYOUT_TSX as page

        self.assertIn('aria-label="Menu"', page)
        self.assertIn('hidden lg:flex', page)
        self.assertIn('{menuOpen && (', page)
        self.assertIn('className="site-menu lg:hidden', page)
        # Every way in is in the folded menu too.
        menu = page[page.index('{menuOpen && ('):page.index('</nav>')]
        self.assertIn('/auth/register', menu)
        self.assertIn('/auth/signin', menu)

    def test_the_starter_homes_leave_the_header_to_the_layout(self):
        from apps.Imagi.Build.services.codegen.prebuilt_apps.home_react import HOME_VIEW_TSX
        from apps.Imagi.ProjectManager.services import quick_home

        quick = quick_home.render('Puddle Lane', {'headline': 'Clean clothes'})
        for name, page in (('scaffold home', HOME_VIEW_TSX), ('quick home', quick)):
            with self.subTest(page=name):
                self.assertNotIn('<header', page)
                self.assertNotIn('<footer', page)

    def test_a_new_app_never_scrolls_sideways(self):
        from apps.Imagi.ProjectManager.services.codegen.templates import vue_main_css

        self.assertIn('overflow-x: clip;', vue_main_css())


class FirstBuildPagesThatDoNotCompileTests(SimpleTestCase):
    """A first-build page Vite can't compile never reaches the app: it was
    the "Invalid end tag" errors a new project opened onto."""

    VIEW = 'frontend/react/src/apps/home/views/HomeView.tsx'

    def setUp(self):
        self.worktree = tempfile.mkdtemp(prefix='imagi-wt-')
        self.project = tempfile.mkdtemp(prefix='imagi-proj-')
        for root in (self.worktree, self.project):
            self.addCleanup(shutil.rmtree, root, True)
        os.makedirs(os.path.join(self.worktree, os.path.dirname(self.VIEW)))
        os.makedirs(os.path.join(self.project, os.path.dirname(self.VIEW)))
        with open(os.path.join(self.worktree, self.VIEW), 'w') as f:
            f.write('export default function HomeView() {\n  return (\n    <section>\n    </div>\n  )\n}\n')
        with open(os.path.join(self.project, self.VIEW), 'w') as f:
            f.write('export default function HomeView() { return <p>quick page</p> }\n')

    def test_the_home_page_does_not_land_early_while_it_does_not_compile(self):
        from types import SimpleNamespace
        from apps.Imagi.ProjectManager.services import initial_build_service

        context = SimpleNamespace(effective_project_path=self.worktree)
        with patch(
            'apps.Imagi.Build.services.frontend_integrity.find_router_contract_problems', return_value=[],
        ), patch(
            'apps.Imagi.Build.services.frontend_integrity.find_auth_link_problems', return_value=[],
        ), patch(
            'apps.Imagi.Build.services.frontend_integrity.find_sfc_problems',
            return_value=[{'file': self.VIEW, 'error': 'Unexpected closing "div" tag does not match opening "section" tag (line 4)'}],
        ) as check:
            landed = initial_build_service._land_page_early(1, self.project, context, self.VIEW)

        self.assertFalse(landed)
        check.assert_called_once_with(self.worktree, [self.VIEW], fallback_roots=[self.project])
        with open(os.path.join(self.project, self.VIEW)) as f:
            self.assertIn('quick page', f.read())

    def test_the_repair_run_is_told_what_does_not_compile(self):
        from apps.Imagi.ProjectManager.services.initial_build_service import build_repair_prompt

        prompt = build_repair_prompt([], sfc_problems=[{'file': self.VIEW, 'error': 'Invalid end tag. (line 3)'}])
        self.assertIn("don't compile", prompt)
        self.assertIn(f'- {self.VIEW}: Invalid end tag. (line 3)', prompt)


class HomePageModelFallbackTests(SimpleTestCase):
    """The home page runs on its own model (Sol, on OpenAI); when that run is
    refused outright, e.g. an exhausted OpenAI balance, the page is built on
    the usual model instead of leaving the founder on a placeholder."""

    def _task(self):
        from types import SimpleNamespace

        task = SimpleNamespace(id=9, review_status='accepted', worktree_path='/nowhere')
        task.refresh_from_db = lambda: None
        return task

    def _service(self, model, result):
        from unittest.mock import MagicMock

        service = MagicMock(model=model, last_run_timing=None)
        service.process.return_value = result
        return service

    def test_a_refused_run_is_retried_once_on_the_fallback_model(self):
        from apps.Imagi.ProjectManager.services import initial_build_service

        sol = self._service('gpt-6.2-sol', {'success': False, 'error': 'insufficient_quota'})
        opus = self._service('claude-opus-5-6', {'success': True})
        landed = initial_build_service._build_and_apply(
            sol, self._task(), None, 1, 'Build the home page', {}, fallback=lambda: opus,
        )
        self.assertTrue(landed)
        sol.process.assert_called_once()
        opus.process.assert_called_once()
        self.assertEqual(opus.process.call_args.kwargs['user_input'], 'Build the home page')

    def test_without_a_fallback_a_refused_run_fails_the_page(self):
        from apps.Imagi.ProjectManager.services import initial_build_service

        sol = self._service('gpt-6.2-sol', {'success': False, 'error': 'insufficient_quota'})
        self.assertFalse(initial_build_service._build_and_apply(
            sol, self._task(), None, 1, 'Build the home page', {},
        ))

    def test_only_a_page_off_the_fallback_model_gets_a_fallback(self):
        from types import SimpleNamespace
        from apps.Imagi.ProjectManager.services import initial_build_service

        builder = {'INITIAL_BUILD_MODEL': 'claude-opus-5-6', 'INITIAL_BUILD_HOME_MODEL': 'gpt-6.2-sol',
                   'INITIAL_BUILD_FALLBACK_MODEL': 'claude-opus-5-6'}
        seen = {}

        def build_and_apply(service, *args, fallback=None, **kwargs):
            seen[service.model] = fallback
            return True

        user = SimpleNamespace(pk=1)
        with patch.object(initial_build_service, '_build_and_apply', side_effect=build_and_apply), \
                patch('django.contrib.auth.get_user_model') as get_user_model, \
                patch('apps.Imagi.Build.services.base_agent.ImagiAgentService',
                      side_effect=lambda model, **kw: SimpleNamespace(model=model)), \
                patch('apps.Imagi.Build.services.api_keys.read_api_key', return_value='sk-test'):
            get_user_model.return_value.objects.get.return_value = user
            for slug in ('home', 'about'):
                page = SimpleNamespace(slug=slug)
                initial_build_service._run_one_page(page, self._task(), 1, 1, 'p', builder, None)

        self.assertEqual(seen['gpt-6.2-sol']().model, 'claude-opus-5-6')
        self.assertIsNone(seen['claude-opus-5-6'])


class DropBusinessToolTablesMigrationTests(TransactionTestCase):
    """Migration 0008 drops the tables the removed Sell, Marketing and Operate
    apps left behind, and does nothing where they never existed."""

    def _migration(self):
        import importlib
        return importlib.import_module(
            'apps.Imagi.ProjectManager.migrations.0008_drop_business_tool_tables'
        )

    def _run(self):
        from django.apps import apps as global_apps
        from django.db import connection
        module = self._migration()
        with connection.schema_editor() as schema_editor:
            module.drop_business_tool_tables(global_apps, schema_editor)

    def test_drops_leftover_tables_and_their_records(self):
        from django.contrib.contenttypes.models import ContentType
        from django.db import connection
        from django.db.migrations.recorder import MigrationRecorder

        with connection.cursor() as cursor:
            cursor.execute('CREATE TABLE "Sell_product" (id integer PRIMARY KEY)')
            cursor.execute('CREATE TABLE "Operate_appmonitor" (id integer PRIMARY KEY)')
        MigrationRecorder.Migration.objects.create(app='Sell', name='0001_initial')
        ContentType.objects.create(app_label='Marketing', model='campaign')

        self._run()

        tables = set(connection.introspection.table_names())
        self.assertNotIn('Sell_product', tables)
        self.assertNotIn('Operate_appmonitor', tables)
        self.assertIn('ProjectManager_project', tables)
        self.assertFalse(MigrationRecorder.Migration.objects.filter(app='Sell').exists())
        self.assertFalse(ContentType.objects.filter(app_label='Marketing').exists())

    def test_does_nothing_where_the_apps_never_were(self):
        from django.db import connection
        before = set(connection.introspection.table_names())
        self._run()
        self.assertEqual(set(connection.introspection.table_names()), before)


@override_settings(PROJECTS_ROOT=_TMP_PROJECTS_ROOT)
class ProjectPictureTests(APITestCase):
    """The picture on an app's card on the projects page."""

    def setUp(self):
        self.user = User.objects.create_user(username='owner', password='pw123456')
        self.other = User.objects.create_user(username='other', password='pw123456')
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.project = Project.objects.create(user=self.user, name='Little Loaf')
        self.url = reverse('project_manager:project-picture', args=[self.project.pk])

    def _picture(self, project=None, version='abc'):
        return ProjectPicture.objects.create(
            project=project or self.project, image=b'\xff\xd8jpeg', version=version,
        )

    def test_gives_the_owner_the_picture(self):
        self._picture()
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp['Content-Type'], 'image/jpeg')
        self.assertEqual(resp.content, b'\xff\xd8jpeg')
        self.assertEqual(resp['X-Picture-Updating'], '0')
        self.assertEqual(resp['X-Picture-Version'], 'abc')

    def test_sends_no_picture_the_browser_already_has(self):
        self._picture()
        resp = self.client.get(self.url, {'have': 'abc'})
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(resp['X-Picture-Version'], 'abc')
        resp = self.client.get(self.url, {'have': 'older'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('private', resp['Cache-Control'])

    def test_says_when_there_is_none_yet_and_one_is_on_its_way(self):
        with patch('apps.Imagi.Build.services.app_pictures.ensure_current', return_value=True) as ensure:
            resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(resp['X-Picture-Updating'], '1')
        self.assertEqual(ensure.call_args.args[1], '')

    def test_never_shows_someone_elses_app(self):
        theirs = Project.objects.create(user=self.other, name='Not Mine')
        self._picture(theirs)
        resp = self.client.get(reverse('project_manager:project-picture', args=[theirs.pk]))
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        self.client.credentials()
        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_401_UNAUTHORIZED)


class EditedWhenWorkLandedMigrationTests(TestCase):
    """Migration 0012 dates apps by the last thread whose work went in."""

    def test_brings_the_date_forward_to_the_last_accepted_thread(self):
        import importlib
        from datetime import timedelta
        from django.apps import apps as global_apps
        from django.utils import timezone
        from apps.Imagi.Build.models import AgentConversation

        user = User.objects.create_user(username='owner', password='pw123456')
        now = timezone.now()

        def app(name, days_old):
            project = Project.objects.create(user=user, name=name)
            Project.objects.filter(pk=project.pk).update(updated_at=now - timedelta(days=days_old))
            return project

        def thread(project, days_old, review_status):
            row = AgentConversation.objects.create(
                user=user, project_id=project.id, kind='task', review_status=review_status,
            )
            AgentConversation.objects.filter(pk=row.pk).update(updated_at=now - timedelta(days=days_old))

        worked_on, renamed_since, only_asked = app('A', 9), app('B', 1), app('C', 9)
        thread(worked_on, 5, 'accepted')
        thread(worked_on, 2, 'accepted')
        thread(renamed_since, 5, 'accepted')
        thread(only_asked, 2, 'dismissed')

        importlib.import_module(
            'apps.Imagi.ProjectManager.migrations.0012_edited_when_work_landed'
        ).date_from_landed_work(global_apps, None)

        def days(project):
            project.refresh_from_db()
            return (now - project.updated_at).days
        self.assertEqual([days(worked_on), days(renamed_since), days(only_asked)], [2, 1, 9])
