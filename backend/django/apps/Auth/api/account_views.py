"""Account settings endpoints Imagi has and generated apps don't.

Kept apart from views.py on purpose: views.py, urls.py and serializers.py are
copied file for file into the sign-in that every generated app ships with
(see test_prebuilt_auth).
"""
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .throttles import LoginRateThrottle


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([LoginRateThrottle])
def change_password_view(request):
    """Change the caller's password after checking the current one."""
    current = request.data.get('current_password') or ''
    new = request.data.get('new_password') or ''
    user = request.user
    if not user.has_usable_password() or not user.check_password(current):
        return Response(
            {'current_password': ['Your current password is not right.']},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if not new:
        return Response(
            {'new_password': ['Enter a new password.']},
            status=status.HTTP_400_BAD_REQUEST,
        )
    try:
        validate_password(new, user=user)
    except DjangoValidationError as e:
        return Response({'new_password': list(e.messages)}, status=status.HTTP_400_BAD_REQUEST)
    user.set_password(new)
    user.save(update_fields=['password'])
    # Keep this browser signed in; other sessions' cookies stop working.
    update_session_auth_hash(request, user)
    return Response({'detail': 'Your password was changed.'})
