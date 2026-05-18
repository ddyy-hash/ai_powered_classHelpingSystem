from __future__ import annotations

import base64
import hashlib
import os
import struct
from typing import Any

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


def _pkcs7_pad(data: bytes, block_size: int = 32) -> bytes:
    pad_len = block_size - (len(data) % block_size)
    return data + bytes([pad_len]) * pad_len


def _pkcs7_unpad(data: bytes) -> bytes:
    pad_len = data[-1]
    if pad_len < 1 or pad_len > 32:
        raise ValueError("Invalid PKCS7 padding")
    return data[:-pad_len]


def _aes_key_bytes(aes_key: str) -> bytes:
    return base64.b64decode(f"{aes_key}=")


def verify_callback_signature(*, token: str, timestamp: str, nonce: str, encrypted: str) -> str:
    pieces = [token, timestamp, nonce, encrypted]
    pieces.sort()
    return hashlib.sha1("".join(pieces).encode("utf-8")).hexdigest()


def encrypt_callback_payload(content: str, *, aes_key: str, owner_key: str) -> str:
    key = _aes_key_bytes(aes_key)
    iv = key[:16]
    random_prefix = os.urandom(16)
    msg = content.encode("utf-8")
    payload = random_prefix + struct.pack(">I", len(msg)) + msg + owner_key.encode("utf-8")
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    encryptor = cipher.encryptor()
    encrypted = encryptor.update(_pkcs7_pad(payload)) + encryptor.finalize()
    return base64.b64encode(encrypted).decode("utf-8")


def decrypt_callback_payload(encrypted: str, *, aes_key: str, owner_key: str) -> str:
    key = _aes_key_bytes(aes_key)
    iv = key[:16]
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    decryptor = cipher.decryptor()
    plain = decryptor.update(base64.b64decode(encrypted)) + decryptor.finalize()
    raw = _pkcs7_unpad(plain)
    msg_len = struct.unpack(">I", raw[16:20])[0]
    msg = raw[20:20 + msg_len]
    received_owner = raw[20 + msg_len:].decode("utf-8")
    if received_owner != owner_key:
        raise ValueError("Invalid callback owner key")
    return msg.decode("utf-8")
