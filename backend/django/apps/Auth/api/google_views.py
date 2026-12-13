"""Google sign-in endpoints.

Kept apart from views.py on purpose: views.py, urls.py and serializers.py are
copied file for file into the sign-in that every generated app ships with
(see test_prebuilt_auth), and generated apps don't offer Google sign-in.
"""
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.Auth.google import (
    NOT_FINISHED_MESSAGE,
    NOT_SET_UP_MESSAGE,
    google_sign_in_configured,
)

from .throttles import LoginRateThrottle


@api_view(['GET'])
@permission_classes([AllowAny])
def sign_in_options_view(request):
    """Which ways to sign in are switched on, for the sign-in pages."""
    return Response({'google': {'available': google_sign_in_configured()}})


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([LoginRateThrottle])
def google_sign_in_view(request):
    """Start Google sign-in.

    Not built yet: answers 503 while Google sign-in is switched off, and 501
    once it is switched on but before the redirect and callback land (see
    apps/Auth/google.py for how linking must work).
    """
    if not google_sign_in_configured():
        return Response(
            {'detail': NOT_SET_UP_MESSAGE},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    return Response(
        {'detail': NOT_FINISHED_MESSAGE},
        status=status.HTTP_501_NOT_IMPLEMENTED,
    )
