import os
import pytest
from qorvia import config, crypto, keyderive


def test_round_trip():
    key = os.urandom(32)
    s = crypto.encrypt(key, "hello Bob", b"aad")
    assert s["ciphertext"] != b"hello Bob"
    assert crypto.decrypt(key, s["nonce"], s["ciphertext"], s["tag"], b"aad") == "hello Bob"


def test_unicode_round_trip():
    key = os.urandom(32)
    s = crypto.encrypt(key, "namaste 🙏 quantum", b"")
    assert crypto.decrypt(key, s["nonce"], s["ciphertext"], s["tag"], b"") == "namaste 🙏 quantum"


def test_tampered_ciphertext_fails():
    key = os.urandom(32)
    s = crypto.encrypt(key, "hello", b"")
    bad = bytes([s["ciphertext"][0] ^ 1]) + s["ciphertext"][1:]
    with pytest.raises(crypto.AuthenticationError):
        crypto.decrypt(key, s["nonce"], bad, s["tag"], b"")


def test_tampered_tag_fails():
    key = os.urandom(32)
    s = crypto.encrypt(key, "hello", b"")
    bad_tag = bytes([s["tag"][0] ^ 1]) + s["tag"][1:]
    with pytest.raises(crypto.AuthenticationError):
        crypto.decrypt(key, s["nonce"], s["ciphertext"], bad_tag, b"")


def test_wrong_key_fails():
    s = crypto.encrypt(os.urandom(32), "hello", b"")
    with pytest.raises(crypto.AuthenticationError):
        crypto.decrypt(os.urandom(32), s["nonce"], s["ciphertext"], s["tag"], b"")


def test_wrong_aad_fails():
    key = os.urandom(32)
    s = crypto.encrypt(key, "hello", b"session-1|alice")
    with pytest.raises(crypto.AuthenticationError):
        crypto.decrypt(key, s["nonce"], s["ciphertext"], s["tag"], b"session-2|alice")


def test_nonce_is_fresh_every_time():
    key = os.urandom(32)
    nonces = {crypto.encrypt(key, "same text", b"")["nonce"] for _ in range(200)}
    assert len(nonces) == 200


def test_bad_key_length_rejected():
    with pytest.raises(ValueError):
        crypto.encrypt(b"short", "x")


def test_short_key_material_raises():
    with pytest.raises(keyderive.InsufficientKeyError):
        keyderive.derive_key([0, 1] * 100)           # 200 bits < 256


def test_derive_key_is_deterministic_and_input_sensitive():
    bits = [(i * 7 + 3) % 2 for i in range(400)]
    k1, k2 = keyderive.derive_key(bits), keyderive.derive_key(list(bits))
    assert k1 == k2 and len(k1) == 32
    flipped = list(bits)
    flipped[10] ^= 1
    assert keyderive.derive_key(flipped) != k1


def test_fingerprint_is_short_and_not_the_key():
    key = os.urandom(32)
    fp = keyderive.fingerprint(key)
    assert len(fp) == 8 and fp != key.hex()[:8]
