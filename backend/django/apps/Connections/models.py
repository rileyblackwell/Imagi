from django.conf import settings
from django.db import models

from .providers import PROVIDERS


class AIAccount(models.Model):
    """A person's own AI account (ChatGPT, Gemini) connected to Imagi.

    Belongs to exactly one user; every query goes through ``request.user``.
    No credentials are stored yet. When the sign-in flows land, keep any
    token encrypted at rest and never send it back to the browser.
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
