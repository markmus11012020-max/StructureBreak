from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from .config import get_settings

settings = get_settings()


def _fernet() -> Fernet:
    raw = settings.secrets_encryption_key.strip()
    if raw:
        key = raw.encode()
    else:
        # Local/dev fallback. Production must set SECRETS_ENCRYPTION_KEY.
        digest = hashlib.sha256(settings.jwt_secret.encode("utf-8")).digest()
        key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_secret(value: str) -> str:
    if not value:
        raise ValueError("secret must not be empty")
    return _fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_secret(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("cannot decrypt secret; check SECRETS_ENCRYPTION_KEY") from exc


def mask_secret(value: str) -> str:
    if len(value) <= 6:
        return "••••"
    return f"••••{value[-4:]}"
