from services.adapt.gateway.dingtalk_app_crypto import (
    decrypt_callback_payload,
    encrypt_callback_payload,
    verify_callback_signature,
)


def test_callback_crypto_round_trip_with_signature():
    token = "callback-token"
    aes_key = "abcdefghijklmnopqrstuvwxyz0123456789ABCDEFG"
    corp_id = "ding-corp-id"
    nonce = "nonce-1"
    timestamp = "1712900000000"

    encrypted = encrypt_callback_payload("hello", aes_key=aes_key, owner_key=corp_id)
    signature = verify_callback_signature(
        token=token,
        timestamp=timestamp,
        nonce=nonce,
        encrypted=encrypted,
    )

    assert isinstance(signature, str)
    decrypted = decrypt_callback_payload(
        encrypted,
        aes_key=aes_key,
        owner_key=corp_id,
    )
    assert decrypted == "hello"
