"""Tests for Task A: Classical channel HMAC-SHA256 authentication."""
import pytest
from qorvia import bb84, classical_auth, config, session


def test_hmac_basic_sign_and_verify():
    secret = b"test-secret-key-12345"
    data = b"Alice announced bases [0, 1, 0, 1]"
    tag = classical_auth.compute_mac("test_label", data, secret)

    # Correct tag matches
    assert classical_auth.verify_mac("test_label", data, tag, secret)

    # Wrong data fails
    assert not classical_auth.verify_mac("test_label", data + b"!", tag, secret)

    # Wrong label fails
    assert not classical_auth.verify_mac("wrong_label", data, tag, secret)

    # Wrong secret fails
    assert not classical_auth.verify_mac("test_label", data, tag, b"wrong-secret")


def test_sign_and_verify_bases():
    bases = [0, 1, 1, 0, 1, 0, 0, 1]
    payload, tag = classical_auth.sign_bases("alice", bases)
    ok, decoded = classical_auth.verify_bases("alice", payload, tag)
    assert ok is True
    assert decoded == bases

    # Tampered payload fails
    tampered_payload = bytearray(payload)
    tampered_payload[0] ^= 0x01
    ok_bad, _ = classical_auth.verify_bases("alice", bytes(tampered_payload), tag)
    assert ok_bad is False

    # Valid JSON with flipped digit still fails HMAC
    import json
    parsed = json.loads(payload.decode("utf-8"))
    parsed[0] ^= 1
    tampered_valid_json = json.dumps(parsed, separators=(",", ":")).encode("utf-8")
    ok_json_tamper, _ = classical_auth.verify_bases("alice", tampered_valid_json, tag)
    assert ok_json_tamper is False


def test_sign_and_verify_sample():
    idx = [2, 5, 7]
    bits = [1, 0, 1]
    payload, tag = classical_auth.sign_sample("alice", idx, bits)
    ok, rec_idx, rec_bits = classical_auth.verify_sample("alice", payload, tag)
    assert ok is True
    assert rec_idx == idx
    assert rec_bits == bits

    # Tampered sample bits fail
    tampered_payload = payload.replace(b'"bits":[1,0,1]', b'"bits":[0,0,1]')
    ok_bad, _, _ = classical_auth.verify_sample("alice", tampered_payload, tag)
    assert ok_bad is False


def test_honest_session_passes_classical_auth():
    """Honest run has auth_ok == True and session is ACCEPTED."""
    s = session.create_session(n=2048, eve=False)
    assert s.result["auth_ok"] is True
    assert s.result["auth_error"] is None
    assert "bases_alice" in s.result["auth_tags"]
    assert "sample_alice" in s.result["auth_tags"]
    assert s.status == session.ACCEPTED


def test_mitm_altering_announced_bases_is_rejected():
    """Man-in-the-middle alters basis announcement: session must be REJECTED_AUTH."""
    s = session.create_session(n=512, eve=False, tamper_mitm={"tamper_bases": True})
    assert s.result["auth_ok"] is False
    assert "Basis announcement HMAC" in s.result["auth_error"]
    assert s.status == session.REJECTED_AUTH
    assert "authentication failed" in s.reason.lower()
    assert s.alice_key is None
    assert s.bob_key is None

    # Chat must stay locked
    view = session.public_view(s)
    assert view["chat_unlocked"] is False
    assert view["status"] == session.REJECTED_AUTH


def test_mitm_altering_sample_bits_is_rejected():
    """Man-in-the-middle alters sample bits: session must be REJECTED_AUTH."""
    s = session.create_session(n=512, eve=False, tamper_mitm={"tamper_sample": True})
    assert s.result["auth_ok"] is False
    assert "Sample announcement HMAC" in s.result["auth_error"]
    assert s.status == session.REJECTED_AUTH
    assert "authentication failed" in s.reason.lower()

    view = session.public_view(s)
    assert view["chat_unlocked"] is False


def test_mitm_corrupting_hmac_tag_is_rejected():
    """Tampering with HMAC tag causes authentication failure and locks chat."""
    s = session.create_session(n=512, eve=False, tamper_mitm={"tamper_tag": True})
    assert s.status == session.REJECTED_AUTH
    view = session.public_view(s)
    assert view["chat_unlocked"] is False
