"""Token authentication that accepts one token per sign-in."""
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed

from apps.Auth.models import SignInToken


class SignInTokenAuthentication(TokenAuthentication):
    """``Authorization: Token <key>``, for a per-device ``SignInToken``.

    A key that isn't a SignInToken is tried as an older account-wide DRF token,
    so nobody signed in before per-device tokens is signed out by the change.
    """

    def authenticate_credentials(self, key):
        try:
            token = SignInToken.objects.select_related('user').get(key=key)
        except SignInToken.DoesNotExist:
            return super().authenticate_credentials(key)
        if not token.user.is_active:
            raise AuthenticationFailed('User inactive or deleted.')
        return (token.user, token)
