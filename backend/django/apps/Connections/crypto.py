"""Encrypting AI account credentials at rest.

Tokens for a person's ChatGPT connection are stored encrypted with Fernet
(AES-128-CBC plus HMAC-SHA256). The key comes from AI_ACCOUNT_ENCRYPTION_KEY
(a Fernet key) when set; otherwise it is derived from Django's SECRET_KEY with
HKDF, so dev and tests need no extra setup. If the key changes, stored tokens
can't be read any more and people simply connect again.
"""

import base64

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings


def _fernet():
    key = getattr(settings, 'AI_ACCOUNT_ENCRYPTION_KEY', '') or ''
    if key:
        return Fernet(key.encode() if isinstance(key, str) else key)
    derived = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b'imagi-ai-accounts',
        info=b'ai-account-token-encryption',
    ).derive(settings.SECRET_KEY.encode())
    return Fernet(base64.urlsafe_b64encode(derived))


def encrypt(value):
    """Encrypt a string; empty stays empty."""
    if not value:
        return ''
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value):
    """Decrypt a stored string, or '' if it is empty or can't be read."""
    if not value:
        return ''
    try:
        return _fernet().decrypt(value.encode()).decode()
    except (InvalidToken, ValueError):
        return ''
