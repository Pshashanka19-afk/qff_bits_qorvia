"""Tests for Task C: Reconciliation (error correction) & Privacy Amplification."""
import hashlib
import random
import numpy as np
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


def test_toeplitz_hash_raises_on_non_positive_len():
    with pytest.raises(ValueError, match="out_len must be positive"):
        postprocessing.toeplitz_hash([1, 0, 1], 0, b"seed")
    with pytest.raises(ValueError, match="out_len must be positive"):
        postprocessing.toeplitz_hash([1, 0, 1], -5, b"seed")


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


def test_amplify_privacy_rejects_qber_above_half():
    alice = [1, 0, 1, 0] * 200
    amp_a, amp_b, target_len, err = postprocessing.amplify_privacy(alice, alice, qber=1.0, leaked_bits=10, session_id="s_bad")
    assert amp_a is None and amp_b is None
    assert ">= 50% is uncorrectable" in err

    amp_a2, _, _, err2 = postprocessing.amplify_privacy(alice, alice, qber=0.5, leaked_bits=10, session_id="s_bad2")
    assert amp_a2 is None
    assert ">= 50% is uncorrectable" in err2


def test_residual_errors_detected_by_64bit_tag():
    """Real test: uncorrected residual bit errors fail the 64-bit verification tag check."""
    n = 500
    alice = [0] * n
    bob = [0] * n
    bob[10] = 1  # 1 bit difference
    # With max_passes=0, reconciliation does not run any error-correction passes,
    # so Bob enters verification with a residual error.
    ok, corrected, leaked, err = postprocessing.reconcile_bits(alice, bob, qber=0.02, max_passes=0)
    assert ok is False
    assert "residual bit errors remain" in err.lower()


def test_toeplitz_gf2_rank_and_balance():
    """Verify Toeplitz matrix full row rank over GF(2) and output bit balance."""
    out_len, in_len = 64, 128
    seed = b"test-toeplitz-rank-seed"
    seed_int = int.from_bytes(hashlib.sha256(seed).digest()[:8], "big")
    rng = np.random.default_rng(seed_int)
    v = rng.integers(0, 2, size=in_len + out_len - 1, dtype=np.uint8)

    mat = np.zeros((out_len, in_len), dtype=np.uint8)
    for i in range(out_len):
        start = out_len - 1 - i
        mat[i] = v[start : start + in_len]

    # GF(2) Gaussian Elimination for Rank
    a = mat.copy()
    rank = 0
    for col in range(in_len):
        if rank >= out_len:
            break
        pivot = None
        for row in range(rank, out_len):
            if a[row, col] == 1:
                pivot = row
                break
        if pivot is not None:
            a[[rank, pivot]] = a[[pivot, rank]]
            for row in range(out_len):
                if row != rank and a[row, col] == 1:
                    a[row] ^= a[rank]
            rank += 1

    assert rank == out_len, f"Toeplitz matrix has deficient GF(2) rank: {rank} < {out_len}"

    # Bit balance test across 100 random vectors
    counts = np.zeros(out_len)
    for _ in range(100):
        x = np.random.randint(0, 2, size=in_len).tolist()
        y = postprocessing.toeplitz_hash(x, out_len, seed)
        counts += np.array(y)
    ratios = counts / 100.0
    assert 0.35 <= np.mean(ratios) <= 0.65


def test_cascade_200_seeded_random_cases():
    """Cascade convergence test over 200 seeded random error configurations (1% to 5% error)."""
    successes = 0
    for seed in range(200):
        rng = random.Random(seed)
        n = 768
        error_rate = rng.uniform(0.01, 0.05)
        alice = [rng.randint(0, 1) for _ in range(n)]
        bob = list(alice)
        for i in range(n):
            if rng.random() < error_rate:
                bob[i] ^= 1

        ok, corrected, leaked, err = postprocessing.reconcile_bits(alice, bob, qber=error_rate)
        if ok and corrected == alice:
            successes += 1

    assert successes == 200, f"Cascade failed on {200 - successes}/200 cases"
