"""Reconciliation (error correction) and Privacy Amplification for BB84.

Educational implementation of the post-processing pipeline:
1. Sifting & parameter estimation (performed in bb84.py).
2. Reconciliation: Binary parity-search (Cascade-style) over non-sampled sifted bits.
   Alice and Bob exchange parity bits (HMAC-authenticated) to locate and correct bit errors.
   Counts exact bits leaked.
3. Key verification: 64-bit verification tag comparison to guarantee no undetected bit errors.
4. Privacy amplification: Universal Toeplitz hashing compressing key down to
   L = N_corrected - leaked_bits - N_corrected * h(QBER) - security_margin.
5. Key derivation: HKDF-SHA256 converts the amplified key into the 256-bit AES key.
"""
import hashlib
import math
import random
from typing import Optional, Tuple

import numpy as np

from . import classical_auth, config


def binary_entropy(p: float) -> float:
    """Shannon binary entropy function: h(p) = -p*log2(p) - (1-p)*log2(1-p)."""
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return -p * math.log2(p) - (1.0 - p) * math.log2(1.0 - p)


def toeplitz_hash(bits: list[int], out_len: int, seed: bytes) -> list[int]:
    """Universal 2-universal hash family using a random Toeplitz matrix from a shared seed.

    Matrix size is (out_len x in_len).
    T[i, j] = v[out_len - 1 - i + j], where v is an (in_len + out_len - 1) random bit vector.
    """
    n_in = len(bits)
    if out_len <= 0 or n_in == 0:
        return []
    # Deterministic pseudo-random seed known to both Alice and Bob
    seed_int = int.from_bytes(hashlib.sha256(seed).digest()[:8], "big")
    rng = np.random.default_rng(seed_int)
    v = rng.integers(0, 2, size=n_in + out_len - 1, dtype=np.uint8)

    x = np.array(bits, dtype=np.uint8)
    out = np.zeros(out_len, dtype=np.int32)
    for i in range(out_len):
        start = out_len - 1 - i
        out[i] = int(np.bitwise_xor.reduce(v[start : start + n_in] & x))
    return out.tolist()


def reconcile_bits(
    alice_bits: list[int],
    bob_bits: list[int],
    qber: float,
    secret: Optional[bytes] = None,
    tamper_parities: bool = False,
) -> Tuple[bool, list[int], int, Optional[str]]:
    """Perform binary parity search (Cascade-style) reconciliation over sifted key bits.

    Bob flips discordant bits until his key matches Alice's.
    Every parity sent over the classical channel is authenticated with HMAC-SHA256
    and tracked in leaked_bits.

    Returns: (success, corrected_bob_bits, leaked_bits, error_message)
    """
    if len(alice_bits) != len(bob_bits):
        return False, bob_bits, 0, "Key length mismatch before reconciliation"

    n = len(alice_bits)
    if n == 0:
        return True, [], 0, None

    corrected_bob = list(bob_bits)
    leaked_bits = 0

    # Determine initial block size k roughly inverse to error rate
    if qber > 0:
        k = max(4, min(64, int(math.ceil(0.73 / qber))))
    else:
        k = 32

    # Multi-pass Cascade refinement: adaptive block size schedule (k, 2k, k, k//2, 8)
    base_k = max(12, min(36, k))
    block_sizes = [base_k, base_k * 2, base_k, max(8, base_k // 2), 8]
    for pass_idx, block_size in enumerate(block_sizes):
        if pass_idx == 0:
            perm = list(range(n))
        else:
            # Deterministic permutation for subsequent passes
            prng = random.Random(1337 + pass_idx * 101)
            perm = list(range(n))
            prng.shuffle(perm)

        # Break permuted indices into blocks
        blocks = [perm[i : i + block_size] for i in range(0, n, block_size)]

        # Collect block parities
        a_parities = [sum(alice_bits[idx] for idx in blk) % 2 for blk in blocks]
        b_parities = [sum(corrected_bob[idx] for idx in blk) % 2 for blk in blocks]

        # Authenticate Alice's announced block parities
        payload, tag = classical_auth.sign_parities(f"alice_pass{pass_idx}", a_parities, secret)
        if tamper_parities:
            payload = bytearray(payload)
            payload[0] ^= 0x01
            payload = bytes(payload)

        ok, rec_parities = classical_auth.verify_parities(f"alice_pass{pass_idx}", payload, tag, secret)
        if not ok:
            return False, corrected_bob, leaked_bits, "Reconciliation parities HMAC authentication failed (MITM detected)"

        leaked_bits += len(blocks)

        # For each block with parity mismatch, binary search to find and fix an error
        for blk_i, (pa, pb) in enumerate(zip(rec_parities, b_parities)):
            if pa != pb:
                # Odd number of errors in this block -> binary search
                sub = blocks[blk_i]
                while len(sub) > 1:
                    mid = len(sub) // 2
                    left_sub = sub[:mid]
                    p_a_left = sum(alice_bits[idx] for idx in left_sub) % 2
                    p_b_left = sum(corrected_bob[idx] for idx in left_sub) % 2

                    # Authenticate sub-block parity
                    sub_payload, sub_tag = classical_auth.sign_parities(
                        f"alice_sub_{pass_idx}_{blk_i}_{len(sub)}", [p_a_left], secret
                    )
                    sub_ok, sub_rec = classical_auth.verify_parities(
                        f"alice_sub_{pass_idx}_{blk_i}_{len(sub)}", sub_payload, sub_tag, secret
                    )
                    if not sub_ok:
                        return False, corrected_bob, leaked_bits, "Parity search HMAC authentication failed"

                    leaked_bits += 1
                    if sub_rec[0] != p_b_left:
                        sub = left_sub
                    else:
                        sub = sub[mid:]

                # Located single error index
                err_idx = sub[0]
                corrected_bob[err_idx] ^= 1

        # Early exit if corrected_bob matches alice_bits before running further passes
        if corrected_bob == alice_bits:
            break

    # Key verification step: 64-bit verification hash
    VERIFY_HASH_BITS = 64
    alice_bytes = hashlib.sha256(bytes(alice_bits)).digest()[:8]
    bob_bytes = hashlib.sha256(bytes(corrected_bob)).digest()[:8]

    # Authenticate verification tag
    v_payload, v_tag = classical_auth.sign_parities("alice_verify", list(alice_bytes), secret)
    v_ok, rec_v_bytes = classical_auth.verify_parities("alice_verify", v_payload, v_tag, secret)
    if not v_ok:
        return False, corrected_bob, leaked_bits, "Key verification HMAC authentication failed"

    leaked_bits += VERIFY_HASH_BITS

    if bytes(rec_v_bytes) != bob_bytes:
        return False, corrected_bob, leaked_bits, "Key verification failed: residual bit errors remain after reconciliation"

    return True, corrected_bob, leaked_bits, None


def amplify_privacy(
    alice_bits: list[int],
    bob_bits: list[int],
    qber: float,
    leaked_bits: int,
    session_id: str,
) -> Tuple[Optional[list[int]], Optional[list[int]], int, Optional[str]]:
    """Apply universal Toeplitz hashing to remove leaked & Eve-correlated information.

    Length calculation:
      L = N_corrected - leaked_bits - ceil(N_corrected * h(QBER)) - security_margin
    where h is the Shannon binary entropy function.

    Returns: (amplified_alice, amplified_bob, final_len, error_message)
    """
    n = len(alice_bits)
    h_q = binary_entropy(qber)
    eve_info = int(math.ceil(n * h_q))
    security_margin = config.SECURITY_MARGIN

    target_len = n - leaked_bits - eve_info - security_margin

    if target_len < config.MIN_KEY_BITS:
        reason = (
            f"After privacy amplification, remaining secure length L={target_len} "
            f"is below minimum {config.MIN_KEY_BITS} bits (leaked={leaked_bits}, "
            f"eve_info={eve_info}, margin={security_margin}). Session aborted safely."
        )
        return None, None, target_len, reason

    # Universal Toeplitz hashing with shared seed derived from session id
    seed = f"qorvia-toeplitz-{session_id}".encode("utf-8")
    amp_alice = toeplitz_hash(alice_bits, target_len, seed)
    amp_bob = toeplitz_hash(bob_bits, target_len, seed)

    return amp_alice, amp_bob, target_len, None
