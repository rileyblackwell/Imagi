import secrets
from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.db import transaction
from django.http import HttpResponseRedirect
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from .. import chatgpt, crypto
from ..models import AIAccount, Connector, PendingAIConnection
from ..providers import PROVIDERS, listed_providers, not_set_up_message, provider_available
from .serializers import ConnectorSerializer

# The cookie that ties a sign-in to the browser that started it.
CONNECT_COOKIE = 'imagi_ai_connect'
CONNECT_COOKIE_PATH = '/api/v1/auth/ai-accounts/'

# Where a sign-in may send people back to: the Connect your AI screen or the
# AI accounts section of Settings. Anything else falls back to the screen.
RETURN_PATHS = ('/imagi/connect', '/settings/ai-accounts')

# After connecting from the Connect your AI screen, people go on to their
# projects (the screen is only for people with nothing connected).
SUCCESS_PATHS = {'/imagi/connect': '/imagi/projects'}


class ConnectRateThrottle(UserRateThrottle):
    rate = '20/hour'


def _unknown_provider():
    return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def ai_accounts_view(request):
    """The AI accounts Imagi supports, with the caller's own connection state."""
    mine = {a.provider: a for a in AIAccount.objects.filter(user=request.user)}
    accounts = []
    for key in listed_providers():
        info = PROVIDERS[key]
        account = mine.get(key)
        accounts.append({
            'provider': key,
            'name': info['name'],
            'note': info['note'],
            'available': provider_available(key),
            'connected': account is not None,
            'plan_enabled': bool(account and account.plan_enabled),
            'account_email': (account.account_email or None) if account else None,
        })
    return Response({'accounts': accounts})


def _return_path(value):
    return value if value in RETURN_PATHS else RETURN_PATHS[0]


def _frontend(path, **query):
    base = (getattr(settings, 'FRONTEND_URL', '') or '').rstrip('/')
    suffix = f'?{urlencode(query)}' if query else ''
    return f'{base}{path}{suffix}'


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([ConnectRateThrottle])
def connect_ai_account_view(request, provider):
    """Start connecting an AI account: answers with the provider's sign-in
    address for the browser to open. Only ChatGPT has a sign-in today."""
    if provider not in PROVIDERS:
        return _unknown_provider()
    if provider != 'openai' or not provider_available(provider):
        return Response(
            {'detail': not_set_up_message(provider)},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    browser = secrets.token_urlsafe(32)
    verifier, challenge = chatgpt.pkce_pair()

    # Drop this person's stale attempts; keep the table small.
    cutoff = timezone.now() - timedelta(seconds=PendingAIConnection.MAX_AGE)
    PendingAIConnection.objects.filter(user=request.user, created_at__lt=cutoff).delete()
    PendingAIConnection.objects.create(
        user=request.user,
        provider=provider,
        state_hash=chatgpt.hash_value(state),
        browser_hash=chatgpt.hash_value(browser),
        code_verifier_encrypted=crypto.encrypt(verifier),
        nonce=nonce,
        next_path=_return_path(request.data.get('next')),
    )
    url = chatgpt.authorize_url(
        state=state,
        nonce=nonce,
        code_challenge=challenge,
    )
    response = Response({'authorize_url': url})
    response.set_cookie(
        CONNECT_COOKIE,
        browser,
        max_age=PendingAIConnection.MAX_AGE,
        path=CONNECT_COOKIE_PATH,
        secure=not settings.DEBUG,
        httponly=True,
        samesite='Lax',
    )
    return response


@api_view(['GET'])
@permission_classes([AllowAny])
def chatgpt_callback_view(request):
    """Where OpenAI sends the browser back after Sign in with ChatGPT.

    Always ends in a redirect to the page the person started from, with
    ``chatgpt=connected`` or ``chatgpt=error&reason=...`` for the page to say
    what happened. Never shows tokens or provider error text.
    """
    state = request.GET.get('state', '')
    browser = request.COOKIES.get(CONNECT_COOKIE, '')
    pending = None
    if state:
        with transaction.atomic():
            pending = (
                PendingAIConnection.objects.select_for_update()
                .filter(state_hash=chatgpt.hash_value(state), provider='openai')
                .first()
            )
            if pending:
                # Single use, whatever happens next.
                pending.delete()

    def finish(origin, **query):
        target = SUCCESS_PATHS.get(origin, origin) if query.get('chatgpt') == 'connected' else origin
        resp = HttpResponseRedirect(_frontend(target, **query))
        resp.delete_cookie(CONNECT_COOKIE, path=CONNECT_COOKIE_PATH)
        return resp

    if not pending:
        return finish(RETURN_PATHS[0], chatgpt='error', reason='expired')
    origin = _return_path(pending.next_path)
    too_old = pending.created_at < timezone.now() - timedelta(seconds=PendingAIConnection.MAX_AGE)
    if too_old:
        return finish(origin, chatgpt='error', reason='expired')
    if not browser or not secrets.compare_digest(chatgpt.hash_value(browser), pending.browser_hash):
        return finish(origin, chatgpt='error', reason='other_browser')
    if request.GET.get('error'):
        reason = 'declined' if request.GET.get('error') == 'access_denied' else 'failed'
        return finish(origin, chatgpt='error', reason=reason)
    if not provider_available('openai'):
        return finish(origin, chatgpt='error', reason='not_set_up')
    issued = request.GET.get('client_id')
    if issued and issued != chatgpt.client_id():
        return finish(origin, chatgpt='error', reason='failed')
    code = request.GET.get('code', '')
    if not code:
        return finish(origin, chatgpt='error', reason='failed')

    try:
        tokens = chatgpt.exchange_code(code, crypto.decrypt(pending.code_verifier_encrypted))
        claims = chatgpt.verify_id_token(tokens.get('id_token', ''), pending.nonce)
    except chatgpt.ChatGPTError:
        return finish(origin, chatgpt='error', reason='failed')
    if not tokens.get('access_token'):
        return finish(origin, chatgpt='error', reason='failed')

    account, _ = AIAccount.objects.get_or_create(user=pending.user, provider='openai')
    chatgpt.save_tokens(account, tokens, claims=claims)
    if not account.plan_enabled:
        return finish(origin, chatgpt='connected', plan='off')
    return finish(origin, chatgpt='connected')


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def disconnect_ai_account_view(request, provider):
    """Disconnect the caller's own account for this provider (if any)."""
    if provider not in PROVIDERS:
        return _unknown_provider()
    for account in AIAccount.objects.filter(user=request.user, provider=provider):
        if provider == 'openai':
            chatgpt.revoke(account)
        account.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def connectors_view(request):
    """List the caller's connectors, or add one."""
    if request.method == 'GET':
        connectors = Connector.objects.filter(user=request.user)
        return Response({'connectors': ConnectorSerializer(connectors, many=True).data})

    if Connector.objects.filter(user=request.user).count() >= Connector.MAX_PER_USER:
        return Response(
            {'detail': f'You can add up to {Connector.MAX_PER_USER} connectors.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    serializer = ConnectorSerializer(data=request.data, context={'request': request})
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    connector = serializer.save(user=request.user)
    return Response(ConnectorSerializer(connector).data, status=status.HTTP_201_CREATED)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def connector_detail_view(request, connector_id):
    """Remove one of the caller's connectors. Someone else's is a 404."""
    deleted, _ = Connector.objects.filter(user=request.user, id=connector_id).delete()
    if not deleted:
        return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
    return Response(status=status.HTTP_204_NO_CONTENT)
