"""One-click deploy: the Deploy button's backend hook (deploy_service)."""

import shutil
import tempfile
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from apps.Imagi.ProjectManager.models import Project
from ..models import Deployment
from ..services import deploy_service
from ..services.deploy_service import DeployError, DeployProvider

User = get_user_model()


class FakeProvider(DeployProvider):
    name = 'fake'

    def __init__(self, fail=False, crash=False, live_url=None):
        self.fail, self.crash, self.live_url = fail, crash, live_url
        self.started = []

    def start(self, deployment):
        if self.crash:
            raise RuntimeError('provider exploded with secret details')
        if self.fail:
            raise DeployError('Your app could not go online.')
        self.started.append(deployment.site_name)
        deployment.provider_ref = {'service': 'svc_1'}

    def refresh(self, deployment):
        if self.live_url:
            deployment.status = 'live'
            deployment.url = self.live_url


class _Base(TestCase):
    def setUp(self):
        root = tempfile.mkdtemp(prefix='deploy_root_')
        self.addCleanup(lambda: shutil.rmtree(root, ignore_errors=True))
        overrides = override_settings(PROJECTS_ROOT=root)
        overrides.enable()
        self.addCleanup(overrides.disable)
        self.user = User.objects.create_user(username='deployer', password='pw123456')
        self.project = Project.objects.create(
            user=self.user, name='My Coffee Shop!', project_path=f'{root}/coffee')

    def use(self, provider):
        patcher = mock.patch.object(deploy_service, 'get_provider', return_value=provider)
        patcher.start()
        self.addCleanup(patcher.stop)
        return provider


class SiteNameTests(_Base):
    def test_made_from_the_project_name(self):
        self.assertEqual(deploy_service.suggest_site_name(self.project), 'my-coffee-shop')

    def test_a_similar_name_when_taken(self):
        other = User.objects.create_user(username='other', password='pw123456')
        theirs = Project.objects.create(user=other, name='x', project_path='/tmp/deploy-x')
        Deployment.objects.create(project=theirs, user=other, site_name='my-coffee-shop')
        self.assertEqual(deploy_service.suggest_site_name(self.project), 'my-coffee-shop-2')

    def test_a_name_with_nothing_usable_falls_back(self):
        self.project.name = '!!'
        self.assertEqual(deploy_service.suggest_site_name(self.project), 'my-app')

    def test_long_names_are_trimmed(self):
        self.project.name = 'a' * 80
        name = deploy_service.suggest_site_name(self.project)
        self.assertEqual(len(name), deploy_service.SITE_NAME_MAX)

    def test_valid_names(self):
        self.assertTrue(deploy_service.is_valid_site_name('shop-2'))
        self.assertFalse(deploy_service.is_valid_site_name('ab'))
        self.assertFalse(deploy_service.is_valid_site_name('-shop'))


class NotSwitchedOnTests(_Base):
    def test_off_by_default(self):
        self.assertIsNone(deploy_service.get_provider())

    @override_settings(ONE_CLICK_DEPLOY_ENABLED=True, RAILWAY_DEPLOY_TOKEN='t',
                       RAILWAY_DEPLOY_WORKSPACE_ID='w')
    def test_railway_when_all_settings_are_set(self):
        self.assertEqual(deploy_service.get_provider().name, 'railway')

    @override_settings(ONE_CLICK_DEPLOY_ENABLED=True, RAILWAY_DEPLOY_TOKEN='t')
    def test_not_without_the_workspace(self):
        self.assertIsNone(deploy_service.get_provider())

    def test_status_says_it_is_coming(self):
        result = deploy_service.deploy_status(self.project)
        self.assertFalse(result['available'])
        self.assertEqual(result['message'], deploy_service.NOT_SET_UP)
        self.assertEqual(result['site_name'], 'my-coffee-shop')
        self.assertIsNone(result['deployment'])

    def test_starting_creates_nothing(self):
        with self.assertRaises(deploy_service.DeployNotAvailable):
            deploy_service.start_deploy(self.project, self.user)
        self.assertFalse(Deployment.objects.exists())


class StartDeployTests(_Base):
    def test_starts_with_the_suggested_name(self):
        provider = self.use(FakeProvider())
        result = deploy_service.start_deploy(self.project, self.user)
        self.assertEqual(result['status'], 'deploying')
        self.assertEqual(result['site_name'], 'my-coffee-shop')
        self.assertEqual(provider.started, ['my-coffee-shop'])
        row = Deployment.objects.get(project=self.project)
        self.assertEqual(row.provider_ref, {'service': 'svc_1'})
        self.assertEqual(row.provider, 'fake')

    def test_a_chosen_name_is_cleaned(self):
        self.use(FakeProvider())
        result = deploy_service.start_deploy(self.project, self.user, 'Best Coffee')
        self.assertEqual(result['site_name'], 'best-coffee')

    def test_a_taken_name_is_refused(self):
        self.use(FakeProvider())
        other = User.objects.create_user(username='other', password='pw123456')
        theirs = Project.objects.create(user=other, name='x', project_path='/tmp/deploy-x')
        Deployment.objects.create(project=theirs, user=other, site_name='best-coffee')
        with self.assertRaisesMessage(ValueError, 'taken'):
            deploy_service.start_deploy(self.project, self.user, 'best-coffee')

    def test_a_bad_name_is_refused(self):
        self.use(FakeProvider())
        with self.assertRaises(ValueError):
            deploy_service.start_deploy(self.project, self.user, '!!')

    def test_deploying_again_keeps_the_name(self):
        self.use(FakeProvider(live_url='https://my-coffee-shop.up.railway.app'))
        deploy_service.start_deploy(self.project, self.user)
        deploy_service.deploy_status(self.project)
        self.project.refresh_from_db()
        again = deploy_service.start_deploy(self.project, self.user)
        self.assertEqual(again['site_name'], 'my-coffee-shop')
        self.assertEqual(Deployment.objects.count(), 1)

    def test_a_deploy_under_way_is_not_started_twice(self):
        provider = self.use(FakeProvider())
        deploy_service.start_deploy(self.project, self.user)
        self.project.refresh_from_db()
        deploy_service.start_deploy(self.project, self.user)
        self.assertEqual(provider.started, ['my-coffee-shop'])

    def test_a_refused_start_is_recorded_in_plain_words(self):
        self.use(FakeProvider(fail=True))
        with self.assertRaises(DeployError):
            deploy_service.start_deploy(self.project, self.user)
        row = Deployment.objects.get(project=self.project)
        self.assertEqual(row.status, 'failed')
        self.assertEqual(row.message, 'Your app could not go online.')

    def test_a_crash_never_shows_the_raw_error(self):
        self.use(FakeProvider(crash=True))
        with self.assertRaises(DeployError):
            deploy_service.start_deploy(self.project, self.user)
        row = Deployment.objects.get(project=self.project)
        self.assertEqual(row.message, deploy_service.FAILED_TO_START)

    def test_status_goes_live_with_the_address(self):
        self.use(FakeProvider(live_url='https://my-coffee-shop.up.railway.app'))
        deploy_service.start_deploy(self.project, self.user)
        self.project.refresh_from_db()
        result = deploy_service.deploy_status(self.project)
        self.assertEqual(result['deployment']['status'], 'live')
        self.assertEqual(result['deployment']['url'], 'https://my-coffee-shop.up.railway.app')
        self.assertIsNotNone(result['deployment']['live_at'])


class DeployEndpointTests(_Base):
    def setUp(self):
        super().setUp()
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.url = reverse('api-project-deploy', args=[self.project.id])

    def test_get_while_off(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['available'])
        self.assertEqual(response.data['site_name'], 'my-coffee-shop')

    def test_post_while_off_is_a_409_and_creates_nothing(self):
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, 409)
        self.assertFalse(Deployment.objects.exists())

    def test_post_starts_a_deploy(self):
        self.use(FakeProvider())
        response = self.client.post(self.url, {'site_name': 'coffee'}, format='json')
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data['deployment']['site_name'], 'coffee')

    def test_bad_site_name_is_a_400(self):
        self.use(FakeProvider())
        response = self.client.post(self.url, {'site_name': '!!'}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_someone_elses_project_is_not_found(self):
        other = User.objects.create_user(username='other', password='pw123456')
        theirs = Project.objects.create(user=other, name='x', project_path='/tmp/deploy-x')
        self.use(FakeProvider())
        url = reverse('api-project-deploy', args=[theirs.id])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {}, format='json').status_code, 404)
        self.assertFalse(Deployment.objects.exists())

    def test_signed_out_is_refused(self):
        self.assertIn(APIClient().get(self.url).status_code, (401, 403))
