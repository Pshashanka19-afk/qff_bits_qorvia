"""Turn raw QKD key bits into a 256-bit AES key.

HKDF-SHA256 is a standard key-derivation function. Here it plays the role of
'privacy amplification'. HONEST LIMIT: it is a practical stand-in; we do not compute a
provable final key length from Eve's possible knowledge (real QKD uses universal hashing).
"""
import hashlib
import hmac

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from . import config


class InsufficientKeyError(Exception):
    """Not enough raw key bits. We fail safely: never pad, never reuse an old key."""


def bits_to_bytes(bits):
    """Pack a list of 0/1 into bytes, dropping a trailing partial byte (deterministic)."""
    usable = (len(bits) // 8) * 8
    out = bytearray()
    for start in range(0, usable, 8):
        byte = 0
        for b in bits[start:start + 8]:
            byte = (byte << 1) | b
        out.append(byte)
    return bytes(out)


def derive_key(bits):
    """Return a 32-byte key from the accepted key bits, or raise InsufficientKeyError."""
    if len(bits) < config.MIN_KEY_BITS:
        raise InsufficientKeyError(
            "only %d key bits, need at least %d" % (len(bits), config.MIN_KEY_BITS))
    raw = bits_to_bytes(bits)
    return HKDF(algorithm=hashes.SHA256(), length=config.KEY_BYTES,
                salt=None, info=config.HKDF_INFO).derive(raw)


def fingerprint(key):
    """Short label (8 hex chars) so the UI can show Alice's and Bob's keys match
    WITHOUT showing the key. Uses HKDF to derive a separate key for the fingerprint
    to maintain strict cryptographic key separation."""
    fp_key = HKDF(algorithm=hashes.SHA256(), length=16,
                  salt=None, info=b"qorvia-fingerprint-v1").derive(key)
    return fp_key.hex()[:8]
