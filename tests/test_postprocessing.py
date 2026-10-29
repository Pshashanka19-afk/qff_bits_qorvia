"""Tests for Task C: Reconciliation (error correction) & Privacy Amplification."""
import random
import pytest
from qorvia import config, postprocessing


def test_binary_entropy():
    assert postprocessing.binary_entropy(0.0) == 0.0
    assert postprocessing.binary_entropy(1.0) == 0.0
    assert pytest.approx(postprocessing.binary_entropy(0.5), 1e-4) == 1.0
    assert 0.49 < postprocessing.binary_entropy(0.11) < 0.51


def test_toeplitz_hash_properties():
    seed = b"test-seed-42"
    alice_bits = [random.randint(0, 1) for _ in range(800)]
    bob_bits = list(alice_bits)

    out_alice = postprocessing.toeplitz_hash(alice_bits, 300, seed)
    out_bob = postprocessing.toeplitz_hash(bob_bits, 300, seed)

    # Identical inputs produce identical amplified outputs
    assert len(out_alice) == 300
    assert out_alice == out_bob

    # One bit difference in input alters the amplified hash
    tampered_input = list(alice_bits)
    tampered_input[0] ^= 1
    out_tampered = postprocessing.toeplitz_hash(tampered_input, 300, seed)
    assert out_tampered != out_alice


def test_reconcile_identical_bits():
    alice = [random.randint(0, 1) for _ in range(500)]
    bob = list(alice)

    ok, corrected, leaked, err = postprocessing.reconcile_bits(alice, bob, qber=0.0)
    assert ok is True
    assert corrected == alice
    assert leaked > 0
    assert err is None


def test_reconcile_corrects_noisy_bits():
    """Simulate a noisy channel with 2.5% bit errors across 800 bits."""
    n = 800
    alice = [random.randint(0, 1) for _ in range(n)]
    bob = list(alice)

    # Flip 20 bits (~2.5% error rate)
    error_indices = random.sample(range(n), 20)
    for idx in error_indices:
        bob[idx] ^= 1

    assert alice != bob

    ok, corrected, leaked, err = postprocessing.reconcile_bits(alice, bob, qber=0.025)
    assert ok is True
    assert corrected == alice  # All 20 errors corrected!
    assert leaked > 0
    assert err is None


def test_tampered_parities_fail():
    """An attacker altering parity announcements causes authentication failure."""
    alice = [random.randint(0, 1) for _ in range(500)]
    bob = list(alice)
    bob[5] ^= 1

    ok, _, _, err = postprocessing.reconcile_bits(alice, bob, qber=0.02, tamper_parities=True)
    assert ok is False
    assert "authentication failed" in err.lower()


def test_privacy_amplification_success_and_failure():
    n = 1000
    alice = [random.randint(0, 1) for _ in range(n)]
    bob = list(alice)

    # Sufficient length remaining
    amp_a, amp_b, target_len, err = postprocessing.amplify_privacy(alice, bob, qber=0.02, leaked_bits=80, session_id="s123")
    assert err is None
    assert target_len >= config.MIN_KEY_BITS
    assert len(amp_a) == target_len
    assert amp_a == amp_b

    # Excessive leak / high QBER leads to safe failure
    amp_a, amp_b, target_len, err = postprocessing.amplify_privacy(alice, bob, qber=0.20, leaked_bits=700, session_id="s123")
    assert amp_a is None
    assert amp_b is None
    assert target_len < config.MIN_KEY_BITS
    assert "below minimum" in err.lower()

