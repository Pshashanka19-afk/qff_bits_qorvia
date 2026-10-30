"""Reconciliation (error correction) and Privacy Amplification for BB84.

Educational implementation of the post-processing pipeline:
1. Sifting & parameter estimation (performed in bb84.py).
2. Reconciliation: Binary parity-search (Cascade with recursive back-tracking) over non-sampled sifted bits.
   Alice and Bob exchange parity bits (HMAC-authenticated) to locate and correct bit errors.
   Counts exact bits leaked.
3. Key verification: 64-bit verification tag comparison makes undetected residual errors extremely unlikely (~2^-64).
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
    if out_len <= 0:
        raise ValueError("out_len must be positive")
    n_in = len(bits)
    if n_in == 0:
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
    session_id: Optional[str] = None,
    max_passes: Optional[int] = None,
) -> Tuple[bool, list[int], int, Optional[str]]:
    """Perform Cascade reconciliation with recursive back-tracking over sifted key bits.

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
    seq_counter = 100

    # Determine initial block size k roughly inverse to error rate
    if qber > 0:
        k = max(16, min(48, int(math.ceil(0.73 / max(qber, 0.005)))))
    else:
        k = 32

    # Progressive doubling block sizes with refinement
    block_sizes = [k, k * 2, k * 4, k * 8, max(8, k // 2)]
    if max_passes is not None:
        block_sizes = block_sizes[:max_passes]

    passes_blocks = []

    def binary_search_error(sub: list[int], pass_label: str) -> Tuple[int, int, Optional[str]]:
        """Binary search inside a discordant block to locate the single error bit."""
        nonlocal seq_counter
        sub_leaks = 0
        curr = list(sub)
        while len(curr) > 1:
            mid = len(curr) // 2
            left_sub = curr[:mid]
            p_a_left = sum(alice_bits[idx] for idx in left_sub) % 2
            p_b_left = sum(corrected_bob[idx] for idx in left_sub) % 2

            seq_counter += 1
            lbl = f"alice_sub_{pass_label}_{len(curr)}_{mid}"
            sub_payload, sub_tag = classical_auth.sign_parities(
                lbl, [p_a_left], secret, session_id=session_id, counter=seq_counter
            )
            sub_ok, sub_rec = classical_auth.verify_parities(
                lbl, sub_payload, sub_tag, secret, session_id=session_id, counter=seq_counter
            )
            if not sub_ok:
                return -1, sub_leaks, "Parity search HMAC authentication failed"

            sub_leaks += 1
            if sub_rec[0] != p_b_left:
                curr = left_sub
            else:
                curr = curr[mid:]
        return curr[0], sub_leaks, None

    for pass_idx, block_size in enumerate(block_sizes):
        if pass_idx == 0:
            perm = list(range(n))
        else:
            prng = random.Random(1337 + pass_idx * 101)
            perm = list(range(n))
            prng.shuffle(perm)

        blocks = [perm[i : i + block_size] for i in range(0, n, block_size)]
        passes_blocks.append(blocks)

        a_parities = [sum(alice_bits[idx] for idx in blk) % 2 for blk in blocks]
        b_parities = [sum(corrected_bob[idx] for idx in blk) % 2 for blk in blocks]

        seq_counter += 1
        lbl = f"alice_pass{pass_idx}"
        payload, tag = classical_auth.sign_parities(
            lbl, a_parities, secret, session_id=session_id, counter=seq_counter
        )
        if tamper_parities:
            payload = bytearray(payload)
            payload[0] ^= 0x01
            payload = bytes(payload)

        ok, rec_parities = classical_auth.verify_parities(
            lbl, payload, tag, secret, session_id=session_id, counter=seq_counter
        )
        if not ok:
            return False, corrected_bob, leaked_bits, "Reconciliation parities HMAC authentication failed (MITM detected)"

        leaked_bits += len(blocks)

        # For each block with parity mismatch, locate and fix an error
        for blk_i, (pa, pb) in enumerate(zip(rec_parities, b_parities)):
            if pa != pb:
                err_idx, lk, err_msg = binary_search_error(blocks[blk_i], f"p{pass_idx}_b{blk_i}")
                if err_msg:
                    return False, corrected_bob, leaked_bits, err_msg
                leaked_bits += lk
                corrected_bob[err_idx] ^= 1

                # Cascade back-tracking through earlier passes
                queue = [err_idx]
                while queue:
                    curr_err = queue.pop(0)
                    for p_prev in range(pass_idx):
                        for prev_i, prev_blk in enumerate(passes_blocks[p_prev]):
                            if curr_err in prev_blk:
                                pa_prev = sum(alice_bits[idx] for idx in prev_blk) % 2
                                pb_prev = sum(corrected_bob[idx] for idx in prev_blk) % 2
                                if pa_prev != pb_prev:
                                    err_prev, lk_prev, b_err_msg = binary_search_error(
                                        prev_blk, f"bt_p{p_prev}_b{prev_i}"
                                    )
                                    if b_err_msg:
                                        return False, corrected_bob, leaked_bits, b_err_msg
                                    leaked_bits += lk_prev
                                    corrected_bob[err_prev] ^= 1
                                    queue.append(err_prev)

    # Key verification step: 64-bit verification tag
    VERIFY_HASH_BITS = 64
    alice_bytes = hashlib.sha256(bytes(alice_bits)).digest()[:8]
    bob_bytes = hashlib.sha256(bytes(corrected_bob)).digest()[:8]

    seq_counter += 1
    v_payload, v_tag = classical_auth.sign_parities(
        "alice_verify", list(alice_bytes), secret, session_id=session_id, counter=seq_counter
    )
    v_ok, rec_v_bytes = classical_auth.verify_parities(
        "alice_verify", v_payload, v_tag, secret, session_id=session_id, counter=seq_counter
    )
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
    if qber >= 0.5:
        return None, None, 0, f"QBER {qber:.1%} >= 50% is uncorrectable; session aborted safely."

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
