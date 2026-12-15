"""How a sign-in gets its token and how signing out ends it.

views.py is shared word for word with the sign-in every generated app ships
(see test_prebuilt_auth), so the token handling that differs lives here.

Imagi gives every sign-in its own token (``SignInToken``), so signing out on
one device ends only that device's sign-in. Before this, an account had one
DRF token shared by every device it was signed in on, and signing out anywhere
deleted it, which signed the account out everywhere. Those older tokens still
work (``SignInTokenAuthentication`` falls back to them) until their device
signs out or signs in again.
"""
from rest_framework.authtoken.models import Token

from apps.Auth.models import SignInToken


def issue_token(user):
    """A new token for this sign-in alone."""
    return SignInToken.objects.create(user=user).key


def revoke_token(request):
    """End the token the request signed in with, and no other."""
    token = getattr(request, 'auth', None)
    if isinstance(token, (SignInToken, Token)):
        token.delete()
