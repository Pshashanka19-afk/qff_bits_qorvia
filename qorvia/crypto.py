"""AES-256-GCM message encryption (authenticated encryption).

- fresh random 12-byte nonce for EVERY message (never reuse a nonce with the same key)
- 16-byte authentication tag: any change to ciphertext, nonce, key or AAD makes decrypt FAIL
- AAD (associated data) is authenticated but not encrypted; we bind session id + sender
"""
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from . import config


class AuthenticationError(Exception):
    """Decryption failed: wrong key, wrong nonce/AAD, or the ciphertext was modified."""


def _check_key(key):
    if not isinstance(key, (bytes, bytearray)) or len(key) != config.KEY_BYTES:
        raise ValueError("key must be exactly %d bytes" % config.KEY_BYTES)


def encrypt(key, plaintext, aad=b""):
    """Encrypt a text message. Returns dict with bytes: nonce, ciphertext, tag."""
    _check_key(key)
    nonce = os.urandom(config.NONCE_BYTES)
    sealed = AESGCM(bytes(key)).encrypt(nonce, plaintext.encode("utf-8"), aad)
    return {"nonce": nonce, "ciphertext": sealed[:-config.TAG_BYTES], "tag": sealed[-config.TAG_BYTES:]}


def decrypt(key, nonce, ciphertext, tag, aad=b""):
    """Decrypt and verify. Raises AuthenticationError on ANY failure (never returns garbage)."""
    _check_key(key)
    try:
        plain = AESGCM(bytes(key)).decrypt(nonce, ciphertext + tag, aad)
    except InvalidTag:
        raise AuthenticationError("authentication failed")
    return plain.decode("utf-8")
