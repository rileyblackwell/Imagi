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

