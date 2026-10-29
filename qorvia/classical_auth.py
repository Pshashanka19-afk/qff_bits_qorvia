"""HMAC authentication for the classical channel in BB84.

Educational note:
Real QKD uses information-theoretic authentication (e.g. Wegman-Carter universal hashing)
with a pre-shared secret key, consuming a small portion of the key for each round.
Our simulation demonstrates the concept using HMAC-SHA256 (a computationally secure MAC)
with a pre-shared secret key from config.
"""
import hashlib
import hmac
import json
from typing import Any, Optional

from . import config


def compute_mac(label: str, data: bytes, secret: Optional[bytes] = None) -> str:
    """Compute HMAC-SHA256 over label:data using the pre-shared secret."""
    if secret is None:
        secret = config.AUTH_SECRET
    msg = label.encode("utf-8") + b":" + data
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


def verify_mac(label: str, data: bytes, tag: str, secret: Optional[bytes] = None) -> bool:
    """Verify HMAC tag using constant-time comparison (hmac.compare_digest)."""
    expected = compute_mac(label, data, secret)
    return hmac.compare_digest(expected, tag)


def sign_bases(sender: str, bases: list[int], secret: Optional[bytes] = None) -> tuple[bytes, str]:
    """Serialize and sign a basis announcement (0 = Z, 1 = X)."""
    payload = json.dumps(bases, separators=(",", ":")).encode("utf-8")
    tag = compute_mac(f"bases_{sender}", payload, secret)
    return payload, tag


def verify_bases(sender: str, payload: bytes, tag: str, secret: Optional[bytes] = None) -> tuple[bool, list[int]]:
    """Verify basis announcement signature and unpack bases."""
    if not verify_mac(f"bases_{sender}", payload, tag, secret):
        return False, []
    try:
        bases = json.loads(payload.decode("utf-8"))
        if not isinstance(bases, list) or not all(b in (0, 1) for b in bases):
            return False, []
        return True, bases
    except Exception:
        return False, []


def sign_sample(sender: str, sample_indices: list[int], sample_bits: list[int], secret: Optional[bytes] = None) -> tuple[bytes, str]:
    """Serialize and sign sample indices and revealed bits."""
    data = {"idx": sample_indices, "bits": sample_bits}
    payload = json.dumps(data, separators=(",", ":")).encode("utf-8")
    tag = compute_mac(f"sample_{sender}", payload, secret)
    return payload, tag


def verify_sample(sender: str, payload: bytes, tag: str, secret: Optional[bytes] = None) -> tuple[bool, list[int], list[int]]:
    """Verify sample announcement and unpack indices and bits."""
    if not verify_mac(f"sample_{sender}", payload, tag, secret):
        return False, [], []
    try:
        d = json.loads(payload.decode("utf-8"))
        return True, d.get("idx", []), d.get("bits", [])
    except Exception:
        return False, [], []


def sign_parities(sender: str, parities: list[int], secret: Optional[bytes] = None) -> tuple[bytes, str]:
    """Serialize and sign parity bits for error reconciliation (Task C)."""
    payload = json.dumps(parities, separators=(",", ":")).encode("utf-8")
    tag = compute_mac(f"parities_{sender}", payload, secret)
    return payload, tag


def verify_parities(sender: str, payload: bytes, tag: str, secret: Optional[bytes] = None) -> tuple[bool, list[int]]:
    """Verify parities message tag."""
    if not verify_mac(f"parities_{sender}", payload, tag, secret):
        return False, []
    try:
        parities = json.loads(payload.decode("utf-8"))
        return True, parities
    except Exception:
        return False, []

