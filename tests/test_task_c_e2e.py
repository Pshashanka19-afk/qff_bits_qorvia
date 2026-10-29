"""End-to-end integration tests for Task C: Reconciliation & Privacy Amplification."""
import pytest
from qorvia import config, session


def test_noisy_channel_no_eve_succeeds_and_both_keys_match():
    """Noisy channel (1.5% noise) previously failed with FAILED_KEY_MISMATCH.

    With Task C (Cascade reconciliation + Toeplitz universal hashing + HKDF),
    bit errors are corrected, privacy amplification removes leaked information,
    and Alice and Bob successfully derive matching 256-bit AES keys!
    """
    s = session.create_session(n=2048, eve=False, noise_rate=0.015)
    assert s.status == session.ACCEPTED
    assert s.alice_key is not None
    assert s.bob_key is not None
    assert s.alice_key == s.bob_key
    assert s.fingerprints["alice"] == s.fingerprints["bob"]

    view = session.public_view(s)
    assert view["reconciled"] is True
    assert view["amplified"] is True
    assert view["leaked_bits"] > 0
    assert view["amplified_bits"] >= config.MIN_KEY_BITS

    # Test full encrypted message exchange over the corrected key
    sent = session.send_message(s.id, "alice", "Testing Qorvia over noisy quantum channel!")
    received = session.receive_message(sent["message_id"])
    assert received["ok"] is True
    assert received["plaintext"] == "Testing Qorvia over noisy quantum channel!"


def test_eve_full_intercept_is_rejected():
    """Full interception Eve raises QBER > 11%, rejecting before key generation."""
    s = session.create_session(n=2048, eve=True, eve_fraction=1.0, noise_rate=0.02)
    assert s.status == session.REJECTED_HIGH_QBER
    assert s.alice_key is None
    assert s.bob_key is None
    assert session.public_view(s)["chat_unlocked"] is False


def test_tampered_reconciliation_parities_fail():
    """MITM modifying parity announcements fails HMAC authentication."""
    s = session.create_session(n=2048, eve=False, noise_rate=0.02, tamper_mitm={"tamper_parities": True})
    assert s.status == session.REJECTED_AUTH
    assert s.alice_key is None
    assert s.bob_key is None
    assert session.public_view(s)["chat_unlocked"] is False


def test_keys_mismatch_never_silently_accepted(monkeypatch):
    """If verification detects residual errors, session fails safely."""
    from qorvia import postprocessing
    # Simulate a corrupted verification where verification returns False
    original_reconcile = postprocessing.reconcile_bits

    def mock_reconcile(*args, **kwargs):
        ok, bits, leaked, err = original_reconcile(*args, **kwargs)
        return False, bits, leaked, "Simulated verification hash mismatch"

    monkeypatch.setattr(postprocessing, "reconcile_bits", mock_reconcile)
    s = session.create_session(n=2048, eve=False, noise_rate=0.02)
    assert s.status == session.FAILED_KEY_MISMATCH
    assert s.alice_key is None
    assert s.bob_key is None

