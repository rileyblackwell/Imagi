import secrets

from django.conf import settings
from django.db import models


class SocialIdentity(models.Model):
    """A way to sign in to an Imagi account through another provider.

    One Imagi account per person: whether someone registers with a username
    and password or with Google, every sign-in method points at the same
    ``User`` row. A password account gains a Google identity when the person
    links it (or, once Google sign-in is turned on, when Google reports a
    *verified* email that matches the account's email). Never link on an
    unverified email: anyone can type someone else's address.
    """

    PROVIDER_GOOGLE = 'google'
    PROVIDER_CHOICES = [(PROVIDER_GOOGLE, 'Google')]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='social_identities',
    )
    provider = models.CharField(max_length=32, choices=PROVIDER_CHOICES)
    # The provider's stable id for the person (Google's ``sub`` claim). Emails
    # can change; this cannot.
    subject = models.CharField(max_length=255)
    email = models.EmailField(blank=True)
    email_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['provider', 'subject'], name='unique_social_identity'
            ),
            # One Google identity per Imagi account.
            models.UniqueConstraint(
                fields=['user', 'provider'], name='unique_social_provider_per_user'
            ),
        ]

    def __str__(self):
        return f'{self.provider}:{self.user_id}'


def _new_token_key():
    return secrets.token_hex(20)


class SignInToken(models.Model):
    """One sign-in's API token: each device that signs in gets its own.

    Signing out deletes only the token that device used, so the account stays
    signed in everywhere else. Sent as ``Authorization: Token <key>``, the same
    header DRF's account-wide token used, and read by
    ``apps.Auth.authentication.SignInTokenAuthentication``.
    """

    key = models.CharField(max_length=40, primary_key=True, default=_new_token_key, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sign_in_tokens',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Sign-in token for {self.user}'
