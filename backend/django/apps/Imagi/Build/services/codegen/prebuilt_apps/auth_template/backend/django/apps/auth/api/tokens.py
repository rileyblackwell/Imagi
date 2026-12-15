"""How a sign-in gets its token and how signing out ends it.

views.py is shared word for word with Imagi's own sign-in, and each side keeps
its own copy of this module: this app uses one DRF token per account, so
signing out on any device signs that account out everywhere.
"""
from rest_framework.authtoken.models import Token


def issue_token(user):
    """The account's token key, made on first sign-in."""
    token, _ = Token.objects.get_or_create(user=user)
    return token.key


def revoke_token(request):
    """End the token the request signed in with."""
    try:
        request.user.auth_token.delete()
    except (Token.DoesNotExist, AttributeError):
        pass
