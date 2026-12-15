from django.conf import settings
from django.db import models

from .providers import PROVIDERS


class AIAccount(models.Model):
    """A person's own AI account (ChatGPT, Gemini) connected to Imagi.

    Belongs to exactly one user; every query goes through ``request.user``.
    Tokens are encrypted at rest (see crypto.py) and never sent back to the
    browser. ``plan_enabled`` says whether the person let Imagi use their plan
    (they can sign in and decline that part).
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='ai_accounts',
    )
    provider = models.CharField(
        max_length=32, choices=[(k, v['name']) for k, v in PROVIDERS.items()]
    )
    account_email = models.EmailField(blank=True)
    connected_at = models.DateTimeField(auto_now_add=True)
    # The provider's own id for the account (the ID token's ``sub``) and the
    # OAuth client it was issued to, so a later sign-in can be matched.
    subject = models.CharField(max_length=255, blank=True)
    client_id = models.CharField(max_length=255, blank=True)
    access_token_encrypted = models.TextField(blank=True)
    refresh_token_encrypted = models.TextField(blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    scopes = models.CharField(max_length=500, blank=True)
    plan_enabled = models.BooleanField(default=False)
    # When the provider last refused a reply because the person's plan had hit
    # its usage limit. Providers don't say when a limit frees up, so this is
    # only "reached at": the usage pop-up shows it until a later reply on the
    # account goes through (see Payments' usage_service).
    plan_limit_reached_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'provider'], name='unique_ai_account_per_provider'
            ),
        ]

    def __str__(self):
        return f'{self.provider}:{self.user_id}'


class Connector(models.Model):
    """A service a person connects so the apps they build can use it.

    Under the hood a connector is an MCP server address (Stripe, for example);
    the UI calls it a connector and never says MCP. Only the name and address
    are kept for now; the apps you build can't use them yet. When sign-in to a
    connector lands, store its credentials encrypted and per user.
    """

    MAX_PER_USER = 25

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='connectors',
    )
    name = models.CharField(max_length=60)
    url = models.URLField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']
        constraints = [
            models.UniqueConstraint(fields=['user', 'url'], name='unique_connector_url_per_user'),
        ]

    def __str__(self):
        return f'{self.name} ({self.user_id})'


class PendingAIConnection(models.Model):
    """One sign-in in progress, from pressing Connect to the provider's reply.

    The callback is a plain browser visit with no Imagi token, so it is matched
    to its person by ``state`` (stored hashed) and checked against a cookie set
    on the Connect press (``browser_hash``), so a link started by someone else
    can't attach their account to yours, or yours to theirs. Single use, and
    only honoured for ``MAX_AGE`` seconds.
    """

    MAX_AGE = 600

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='pending_ai_connections',
    )
    provider = models.CharField(max_length=32)
    state_hash = models.CharField(max_length=64, unique=True)
    browser_hash = models.CharField(max_length=64)
    code_verifier_encrypted = models.TextField()
    nonce = models.CharField(max_length=128)
    next_path = models.CharField(max_length=200, default='/imagi/connect')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'pending {self.provider}:{self.user_id}'
