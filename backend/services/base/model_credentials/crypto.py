from __future__ import annotations

import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet

from common.core.config import settings


def mask_api_key(api_key: str | None) -> str:
    if not api_key:
        return ""

    value = api_key.strip()
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:3]}****{value[-4:]}"


def _derive_fernet_secret(raw_secret: str) -> bytes:
    digest = hashlib.sha256(raw_secret.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


@lru_cache()
def get_credential_fernet(secret: str | None = None) -> Fernet:
    raw_secret = (secret or settings.CREDENTIAL_ENCRYPTION_KEY or settings.SECRET_KEY).strip()
    if not raw_secret:
        raise RuntimeError("Credential encryption secret is not configured")
    return Fernet(_derive_fernet_secret(raw_secret))


def encrypt_api_key(api_key: str, secret: str | None = None) -> str:
    return get_credential_fernet(secret).encrypt(api_key.encode("utf-8")).decode("utf-8")


def decrypt_api_key(token: str, secret: str | None = None) -> str:
    return get_credential_fernet(secret).decrypt(token.encode("utf-8")).decode("utf-8")
