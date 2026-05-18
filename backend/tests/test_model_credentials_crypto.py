from services.base.model_credentials.crypto import (
    decrypt_api_key,
    encrypt_api_key,
    mask_api_key,
)


def test_mask_api_key_keeps_prefix_and_suffix():
    masked = mask_api_key("sk-1234567890abcdef")

    assert masked.startswith("sk-")
    assert masked.endswith("cdef")
    assert "****" in masked


def test_encrypt_and_decrypt_api_key_round_trip():
    secret = "0123456789abcdef0123456789abcdef"
    encrypted = encrypt_api_key("demo-secret-key", secret)

    assert encrypted != "demo-secret-key"
    assert decrypt_api_key(encrypted, secret) == "demo-secret-key"
