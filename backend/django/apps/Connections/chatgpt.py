"""Connecting a person's ChatGPT account ("Sign in with ChatGPT").

OpenAI's flow is OAuth 2.0 authorization code with PKCE, plus OpenID Connect
for who the person is. Imagi is a hosted web app, so it uses a client that
OpenAI issues through its partner program (platform.openai.com/oauth-apps):
the open-source flow only allows a callback on 127.0.0.1, which a website
can't use. https://developers.openai.com/siwc/website
https://developers.openai.com/siwc/token-sharing-open-source/sign-in

Plan usage needs the scopes ``offline_access resource.invoke
chatgpt.tokens.use.direct`` and ``resource=https://api.openai.com/v1``; the
person can sign in and still decline plan use, so the granted scopes are
checked and kept (``AIAccount.plan_enabled``).

Settings:
- OPENAI_CLIENT_ID: the client OpenAI issues (``oaiapp_...``). Required.
- OPENAI_CLIENT_SECRET: only for a confidential client; sent by HTTP Basic.
- CHATGPT_REDIRECT_URI: the exact callback registered with OpenAI. Defaults
  to FRONTEND_URL + /api/v1/auth/ai-accounts/openai/callback/.
- CHATGPT_SCOPES: defaults to identity plus plan usage.
- CHATGPT_CONNECT_ENABLED: the switch.
"""

import base64
import hashlib
import logging
import secrets
from datetime import timedelta
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from . import crypto

logger = logging.getLogger(__name__)

ISSUER = 'https://auth.openai.com'
AUTHORIZE_URL = 'https://auth.openai.com/api/accounts/authorize'
TOKEN_URL = 'https://auth.openai.com/api/accounts/oauth/token'
JWKS_URL = 'https://auth.openai.com/.well-known/jwks.json'
DISCOVERY_URL = 'https://auth.openai.com/.well-known/openid-configuration'
RESOURCE = 'https://api.openai.com/v1'
PLAN_SCOPE = 'chatgpt.tokens.use.direct'
DEFAULT_SCOPES = 'openid profile email offline_access resource.invoke chatgpt.tokens.use.direct'
HTTP_TIMEOUT = 15
# Refresh a little before the access token runs out.
REFRESH_MARGIN = timedelta(minutes=2)


class ChatGPTError(Exception):
    """Something went wrong talking to OpenAI. ``code`` is safe to show."""

    def __init__(self, code, detail=''):
        super().__init__(detail or code)
        self.code = code


def client_id():
    return getattr(settings, 'OPENAI_CLIENT_ID', '') or ''


def redirect_uri():
    explicit = getattr(settings, 'CHATGPT_REDIRECT_URI', '') or ''
    if explicit:
        return explicit
    base = (getattr(settings, 'FRONTEND_URL', '') or '').rstrip('/')
    return f'{base}/api/v1/auth/ai-accounts/openai/callback/'


def scopes():
    return getattr(settings, 'CHATGPT_SCOPES', '') or DEFAULT_SCOPES


def hash_value(value):
    return hashlib.sha256(value.encode()).hexdigest()


def pkce_pair():
    """A fresh PKCE verifier and its S256 challenge (base64url, no padding)."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b'=').decode()
    return verifier, challenge


def authorize_url(*, state, nonce, code_challenge, login_hint=''):
    params = {
        'client_id': client_id(),
        'response_type': 'code',
        'redirect_uri': redirect_uri(),
        'scope': scopes(),
        'state': state,
        'nonce': nonce,
        'code_challenge': code_challenge,
        'code_challenge_method': 'S256',
    }
    if PLAN_SCOPE in scopes().split():
        params['resource'] = RESOURCE
    if login_hint:
        params['login_hint'] = login_hint
    return f'{AUTHORIZE_URL}?{urlencode(params)}'


def _token_request(data):
    """POST to the token endpoint, with Basic auth for a confidential client."""
    secret = getattr(settings, 'OPENAI_CLIENT_SECRET', '') or ''
    auth = (client_id(), secret) if secret else None
    try:
        resp = requests.post(
            TOKEN_URL,
            data=data,
            auth=auth,
            headers={'Accept': 'application/json'},
            timeout=HTTP_TIMEOUT,
        )
    except requests.RequestException as exc:
        logger.warning('ChatGPT token request failed: %s', exc.__class__.__name__)
        raise ChatGPTError('unreachable') from exc
    if resp.status_code != 200:
        try:
            error = resp.json().get('error', '')
        except ValueError:
            error = ''
        logger.warning('ChatGPT token endpoint said %s (%s)', resp.status_code, error)
        raise ChatGPTError('invalid_grant' if error == 'invalid_grant' else 'token_failed')
    try:
        return resp.json()
    except ValueError as exc:
        raise ChatGPTError('token_failed') from exc


def exchange_code(code, code_verifier):
    data = {
        'grant_type': 'authorization_code',
        'code': code,
        'redirect_uri': redirect_uri(),
        'client_id': client_id(),
        'code_verifier': code_verifier,
    }
    if PLAN_SCOPE in scopes().split():
        data['resource'] = RESOURCE
    return _token_request(data)


_jwks_client = None


def _signing_key(id_token):
    global _jwks_client
    import jwt  # PyJWT, installed with the project's dependencies

    if _jwks_client is None:
        _jwks_client = jwt.PyJWKClient(JWKS_URL, cache_keys=True, timeout=HTTP_TIMEOUT)
    return _jwks_client.get_signing_key_from_jwt(id_token).key


def verify_id_token(id_token, nonce):
    """Check the ID token's signature, issuer, audience, expiry and nonce."""
    import jwt

    if not id_token:
        raise ChatGPTError('no_identity')
    try:
        claims = jwt.decode(
            id_token,
            key=_signing_key(id_token),
            algorithms=['RS256', 'ES256'],
            audience=client_id(),
            issuer=ISSUER,
            options={'require': ['exp', 'iat', 'sub']},
        )
    except Exception as exc:  # any PyJWT or key-fetch failure
        logger.warning('ChatGPT ID token rejected: %s', exc.__class__.__name__)
        raise ChatGPTError('bad_identity') from exc
    if not secrets.compare_digest(str(claims.get('nonce', '')), nonce):
        raise ChatGPTError('bad_identity')
    return claims


def save_tokens(account, tokens, *, claims=None):
    """Store fresh tokens on the account (encrypted). Rotated refresh tokens
    replace the old one; a refresh that returns none keeps it."""
    granted = tokens.get('scope')
    if granted is not None:
        account.scopes = granted if isinstance(granted, str) else ' '.join(granted)
    account.plan_enabled = PLAN_SCOPE in account.scopes.split()
    account.access_token_encrypted = crypto.encrypt(tokens.get('access_token', ''))
    if tokens.get('refresh_token'):
        account.refresh_token_encrypted = crypto.encrypt(tokens['refresh_token'])
    expires_in = tokens.get('expires_in')
    try:
        account.expires_at = timezone.now() + timedelta(seconds=int(expires_in))
    except (TypeError, ValueError):
        account.expires_at = None
    if claims:
        account.subject = str(claims.get('sub', ''))[:255]
        email = claims.get('email') or ''
        account.account_email = email if '@' in email else account.account_email
    account.client_id = client_id()
    account.save()


def access_token_for(user):
    """A current access token for the person's ChatGPT plan, refreshing it if
    needed, or None when they haven't connected or haven't allowed plan use.

    Refreshes run under a row lock so two requests don't race and both spend
    the same rotating refresh token.
    """
    from .models import AIAccount

    with transaction.atomic():
        account = (
            AIAccount.objects.select_for_update()
            .filter(user=user, provider='openai')
            .first()
        )
        if not account or not account.plan_enabled:
            return None
        token = crypto.decrypt(account.access_token_encrypted)
        fresh = account.expires_at and account.expires_at - REFRESH_MARGIN > timezone.now()
        if token and fresh:
            return token
        refresh = crypto.decrypt(account.refresh_token_encrypted)
        if not refresh:
            return None
        tokens = _token_request({
            'grant_type': 'refresh_token',
            'client_id': account.client_id or client_id(),
            'refresh_token': refresh,
            'resource': RESOURCE,
        })
        save_tokens(account, tokens)
        return tokens.get('access_token') or None


def revoke(account):
    """Tell OpenAI to drop the connection's refresh token. Best effort: the
    account is removed on Imagi's side either way, and people can also
    disconnect Imagi in ChatGPT's settings."""
    refresh = crypto.decrypt(account.refresh_token_encrypted)
    if not refresh:
        return
    try:
        endpoint = requests.get(DISCOVERY_URL, timeout=HTTP_TIMEOUT).json().get('revocation_endpoint')
        if not endpoint:
            return
        secret = getattr(settings, 'OPENAI_CLIENT_SECRET', '') or ''
        requests.post(
            endpoint,
            data={
                'token': refresh,
                'token_type_hint': 'refresh_token',
                'client_id': account.client_id or client_id(),
            },
            auth=(client_id(), secret) if secret else None,
            timeout=HTTP_TIMEOUT,
        )
    except (requests.RequestException, ValueError) as exc:
        logger.warning('ChatGPT revoke failed: %s', exc.__class__.__name__)
