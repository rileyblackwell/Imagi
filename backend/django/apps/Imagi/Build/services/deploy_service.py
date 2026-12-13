"""One-click deploy: put a project's app online and give back its address.

The workspace's Deploy button talks to this module only. It picks the site
name (from the project's name, with a similar one if that's taken), starts a
deploy through the configured provider, and reports where it stands.

The provider is a hook. Railway is the first one: it will build the app's
Docker image and run it as its own service, isolated per user and per app,
and return its public address. Until Railway is configured for Imagi,
``get_provider()`` returns None and the workspace says deploying isn't
switched on yet; nothing is created and nothing is charged.

To switch it on, finish ``RailwayProvider`` (the steps are listed on it) and
set the settings it reads. Nothing else here needs to change.
"""

from __future__ import annotations

import logging
import re

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

logger = logging.getLogger(__name__)

SITE_NAME_MIN = 3
SITE_NAME_MAX = 40
SITE_NAME_RE = re.compile(r'^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$')
FALLBACK_SITE_NAME = 'my-app'

NOT_SET_UP = "One-click deploy isn't switched on yet. It's coming soon."
FAILED_TO_START = "Your app couldn't go online just now. Please try again in a few minutes."


class DeployNotAvailable(Exception):
    """Deploying isn't switched on (no provider configured)."""


class DeployError(Exception):
    """A deploy couldn't start; the message is safe to show the person."""


class DeployProvider:
    """What a hosting provider does for one-click deploy.

    ``start`` begins putting the app online and records the provider's ids
    in ``deployment.provider_ref``. ``refresh`` checks on it and sets
    ``status`` ('deploying', 'live' or 'failed'), ``url`` once live and a
    plain ``message`` if it failed. Both save nothing: the caller does.
    """

    name = ''

    def start(self, deployment) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    def refresh(self, deployment) -> None:  # pragma: no cover - interface
        raise NotImplementedError


class RailwayProvider(DeployProvider):
    """Deploys to Railway, in Imagi's own Railway workspace.

    Not wired up yet: Riley is setting up the Railway side. When it is, the
    steps are:

    1. Build the project into a Docker image (its Dockerfile, or one Imagi
       writes for a React + Django app).
    2. Create a Railway project for the user's app in the Imagi workspace
       (one per app, so each user and each app stays isolated), or reuse the
       one in ``deployment.provider_ref``.
    3. Deploy the image as a service and ask for a domain named after
       ``deployment.site_name`` (``<site_name>.up.railway.app``).
    4. ``refresh`` reads the deployment's status and sets ``url`` when live.

    It's used only when ``ONE_CLICK_DEPLOY_ENABLED`` is on and
    ``RAILWAY_DEPLOY_TOKEN`` and ``RAILWAY_DEPLOY_WORKSPACE_ID`` are set.
    """

    name = 'railway'

    @staticmethod
    def is_configured() -> bool:
        return bool(
            getattr(settings, 'RAILWAY_DEPLOY_TOKEN', '')
            and getattr(settings, 'RAILWAY_DEPLOY_WORKSPACE_ID', '')
            and getattr(settings, 'ONE_CLICK_DEPLOY_ENABLED', False)
        )

    def start(self, deployment) -> None:
        raise DeployError(FAILED_TO_START)

    def refresh(self, deployment) -> None:
        return None


def get_provider() -> DeployProvider | None:
    """The provider that does deploys, or None while deploying is off."""
    if RailwayProvider.is_configured():
        return RailwayProvider()
    return None


# ---------------------------------------------------------------------------
# Site names
# ---------------------------------------------------------------------------

def clean_site_name(raw: str) -> str:
    """A name as it would appear in the address: lowercase letters, digits
    and hyphens, trimmed to the allowed length."""
    name = slugify(raw or '').replace('_', '-')
    name = re.sub(r'-{2,}', '-', name).strip('-')
    return name[:SITE_NAME_MAX].strip('-')


def is_valid_site_name(name: str) -> bool:
    return SITE_NAME_MIN <= len(name) <= SITE_NAME_MAX and bool(SITE_NAME_RE.match(name))


def _taken(name: str, project_id: int | None) -> bool:
    from ..models import Deployment
    qs = Deployment.objects.filter(site_name=name)
    if project_id is not None:
        qs = qs.exclude(project_id=project_id)
    return qs.exists()


def suggest_site_name(project) -> str:
    """The project's own site name if it has one, else one made from its
    name, with a number added when that's taken."""
    if _has_deployment(project):
        return project.deployment.site_name
    base = clean_site_name(project.name)
    if len(base) < SITE_NAME_MIN:
        base = FALLBACK_SITE_NAME
    name = base
    n = 2
    while _taken(name, project.id):
        suffix = f'-{n}'
        name = base[:SITE_NAME_MAX - len(suffix)].strip('-') + suffix
        n += 1
    return name


def _has_deployment(project) -> bool:
    from ..models import Deployment
    try:
        project.deployment
    except Deployment.DoesNotExist:
        return False
    return True


# ---------------------------------------------------------------------------
# What the workspace reads and does
# ---------------------------------------------------------------------------

def serialize(deployment) -> dict | None:
    if deployment is None:
        return None
    return {
        'site_name': deployment.site_name,
        'status': deployment.status,
        'url': deployment.url or None,
        'message': deployment.message or None,
        'started_at': deployment.started_at.isoformat() if deployment.started_at else None,
        'live_at': deployment.live_at.isoformat() if deployment.live_at else None,
    }


def deploy_status(project) -> dict:
    """What the Deploy button shows for a project the caller owns."""
    provider = get_provider()
    deployment = project.deployment if _has_deployment(project) else None
    if deployment is not None and deployment.status == 'deploying' and provider is not None:
        _refresh(provider, deployment)
    return {
        'available': provider is not None,
        'message': None if provider is not None else NOT_SET_UP,
        'site_name': suggest_site_name(project),
        'deployment': serialize(deployment),
    }


def start_deploy(project, user, site_name: str | None = None) -> dict:
    """Start putting the project's app online (or online again).

    Raises DeployNotAvailable while deploying is off, ValueError for a site
    name that can't be used, and DeployError when the provider couldn't
    start it.
    """
    provider = get_provider()
    if provider is None:
        raise DeployNotAvailable(NOT_SET_UP)

    from ..models import Deployment
    with transaction.atomic():
        existing = (
            Deployment.objects.select_for_update().filter(project=project).first()
        )
        if site_name:
            name = clean_site_name(site_name)
            if not is_valid_site_name(name):
                raise ValueError(
                    'Use 3 to 40 letters, numbers or hyphens for the site name.'
                )
            if _taken(name, project.id):
                raise ValueError('That site name is taken. Try another one.')
        elif existing is not None:
            name = existing.site_name
        else:
            name = suggest_site_name(project)

        if existing is not None and existing.status == 'deploying':
            return serialize(existing)

        deployment = existing or Deployment(project=project, user=user)
        deployment.site_name = name
        deployment.status = 'deploying'
        deployment.message = ''
        deployment.provider = provider.name
        deployment.started_at = timezone.now()
        deployment.save()

    try:
        provider.start(deployment)
    except DeployError as e:
        deployment.status = 'failed'
        deployment.message = str(e)[:255]
        deployment.save(update_fields=['status', 'message', 'updated_at'])
        raise
    except Exception:
        logger.exception('Deploy failed to start for project %s', project.id)
        deployment.status = 'failed'
        deployment.message = FAILED_TO_START
        deployment.save(update_fields=['status', 'message', 'updated_at'])
        raise DeployError(FAILED_TO_START)
    deployment.save()
    return serialize(deployment)


def _refresh(provider: DeployProvider, deployment) -> None:
    try:
        provider.refresh(deployment)
    except Exception:
        logger.exception('Deploy status check failed for %s', deployment.site_name)
        return
    if deployment.status == 'live' and deployment.live_at is None:
        deployment.live_at = timezone.now()
    if deployment.status == 'failed' and not deployment.message:
        deployment.message = FAILED_TO_START
    deployment.save()
