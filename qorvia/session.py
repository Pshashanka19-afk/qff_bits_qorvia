"""Session logic: runs BB84, decides ACCEPTED / REJECTED / FAILED, and gates messaging.

Rule: messaging works ONLY when status == ACCEPTED (enforced here, on the server side).
Alice encrypts with HER derived key and Bob decrypts with HIS derived key, so successful
decryption is real proof that the two QKD-derived keys match.
Keys never leave this module: public views contain only fingerprints and public data.
"""
import secrets
from dataclasses import dataclass, field
from typing import Optional

from . import bb84, config, crypto, keyderive, postprocessing

ACCEPTED = "ACCEPTED"
REJECTED_HIGH_QBER = "REJECTED_HIGH_QBER"
REJECTED_AUTH = "REJECTED_AUTH"
FAILED_INSUFFICIENT = "FAILED_INSUFFICIENT"
FAILED_KEY_MISMATCH = "FAILED_KEY_MISMATCH"


class SessionNotAccepted(Exception):
    """Tried to send on a session that was not accepted (maps to HTTP 409)."""


class NotFound(Exception):
    """Unknown session or message id (maps to HTTP 404)."""


@dataclass
class Session:
    id: str
    status: str
    reason: str
    result: dict = field(repr=False)
    alice_key: Optional[bytes] = field(default=None, repr=False)
    bob_key: Optional[bytes] = field(default=None, repr=False)
    fingerprints: Optional[dict] = None
    msg_counter: int = 0


@dataclass
class Message:
    id: str
    session_id: str
    sender: str
    nonce: bytes
    ciphertext: bytes
    tag: bytes
    aad: bytes


_SESSIONS = {}
_MESSAGES = {}
MAX_STORED_SESSIONS = 500
MAX_STORED_MESSAGES = 1000


def process_reconciliation_and_pa(result, session_id="s_default", tamper_mitm=None):
    """Run Task C: Reconciliation (error correction) and Privacy Amplification."""
    if not config.ENABLE_RECONCILIATION:
        return True, None

    a_bits = result.get("alice_key_bits", [])
    b_bits = result.get("bob_key_bits", [])
    qber = result.get("qber", 0.0)
    if qber is None:
        qber = 0.0

    if not a_bits:
        return True, None

    tamper_parities = bool(tamper_mitm and tamper_mitm.get("tamper_parities"))
    rec_ok, corrected_bob, leaked_bits, rec_err = postprocessing.reconcile_bits(
        a_bits, b_bits, qber, secret=config.AUTH_SECRET, tamper_parities=tamper_parities, session_id=session_id
    )
    result["leaked_bits"] = leaked_bits
    result["reconciled"] = True

    if not rec_ok:
        if "authentication failed" in (rec_err or "").lower():
            result["auth_ok"] = False
            result["auth_error"] = rec_err
            return False, (REJECTED_AUTH, f"Reconciliation classical authentication failed: {rec_err}")
        return False, (FAILED_KEY_MISMATCH, f"Reconciliation verification failed: {rec_err}")

    # Update Bob's key bits with the reconciled (error-corrected) bits
    result["bob_key_bits"] = corrected_bob

    if config.ENABLE_PRIVACY_AMPLIFICATION:
        amp_a, amp_b, target_len, pa_err = postprocessing.amplify_privacy(
            a_bits, corrected_bob, qber, leaked_bits, session_id=session_id
        )
        result["amplified"] = True
        result["amplified_bits"] = target_len
        if amp_a is None:
            return False, (FAILED_INSUFFICIENT, pa_err)
        result["alice_key_bits"] = amp_a
        result["bob_key_bits"] = amp_b

    return True, None


def decide(result):
    """Turn a bb84 result into (status, reason, alice_key, bob_key, fingerprints).

    Order matters. Aborting is always the safe direction.
    1. If classical channel authentication failed -> REJECTED_AUTH.
    2. If sample is empty -> FAILED_INSUFFICIENT.
    3. If QBER is above abort threshold -> REJECTED_HIGH_QBER.
    4. If sample is too small -> FAILED_INSUFFICIENT.
    5. Key derivation -> check key match.
    """
    if not result.get("auth_ok", True):
        return (REJECTED_AUTH,
                "Classical channel authentication failed: %s" % result.get("auth_error", "tag mismatch"),
                None, None, None)

    qber, sample = result["qber"], result["sample_size"]
    if sample == 0:
        return FAILED_INSUFFICIENT, "no sample bits available to estimate the error rate", None, None, None
    if qber > config.QBER_THRESHOLD:
        return (REJECTED_HIGH_QBER,
                "QBER %.1f%% is above the %.0f%% threshold" % (qber * 100, config.QBER_THRESHOLD * 100),
                None, None, None)
    if sample < config.MIN_SAMPLE:
        return (FAILED_INSUFFICIENT,
                "sample of %d bits is too small to trust (need %d); try more qubits" % (sample, config.MIN_SAMPLE),
                None, None, None)
    try:
        alice_key = keyderive.derive_key(result["alice_key_bits"])
        bob_key = keyderive.derive_key(result["bob_key_bits"])
    except keyderive.InsufficientKeyError as e:
        return FAILED_INSUFFICIENT, "not enough key material: %s" % e, None, None, None
    fps = {"alice": keyderive.fingerprint(alice_key), "bob": keyderive.fingerprint(bob_key)}
    if alice_key != bob_key:
        return (FAILED_KEY_MISMATCH, "QBER was acceptable but the two derived keys differ; discarded",
                None, None, fps)
    return (ACCEPTED, "QBER %.1f%% is within the %.0f%% threshold" % (qber * 100, config.QBER_THRESHOLD * 100),
            alice_key, bob_key, fps)


def create_session(n=config.N_DEFAULT, eve=False, eve_fraction=1.0, noise_rate=0.0, tamper_mitm=None):
    # 128-bit session ID with collision retry and storage cap
    while True:
        session_id = "s_" + secrets.token_hex(16)
        if session_id not in _SESSIONS:
            break
    if len(_SESSIONS) >= MAX_STORED_SESSIONS:
        oldest = next(iter(_SESSIONS))
        _SESSIONS.pop(oldest, None)

    result = bb84.run_bb84(n, eve=eve, eve_fraction=eve_fraction, noise_rate=noise_rate, tamper_mitm=tamper_mitm, session_id=session_id)

    # Post-processing pipeline (Reconciliation & Privacy Amplification)
    # Only run postprocessing if classical authentication passed, sample is large enough to trust,
    # and QBER is within the security abort threshold!
    if (result.get("auth_ok", True)
            and result.get("sample_size", 0) >= config.MIN_SAMPLE
            and result.get("qber") is not None
            and result["qber"] <= config.QBER_THRESHOLD):
        ok, fail_tuple = process_reconciliation_and_pa(result, session_id=session_id, tamper_mitm=tamper_mitm)
        if not ok:
            status, reason = fail_tuple
            s = Session(id=session_id, status=status, reason=reason, result=result,
                        alice_key=None, bob_key=None, fingerprints=None)
            _SESSIONS[s.id] = s
            return s

    status, reason, a_key, b_key, fps = decide(result)
    s = Session(id=session_id, status=status, reason=reason, result=result,
                alice_key=a_key, bob_key=b_key, fingerprints=fps)
    _SESSIONS[s.id] = s
    return s


def get_session(session_id):
    try:
        return _SESSIONS[session_id]
    except KeyError:
        raise NotFound("unknown session")


def public_view(s):
    """Everything the browser may see. No keys, no unsampled key bits (masked with '?')."""
    r = s.result
    return {
        "session_id": s.id, "status": s.status, "reason": s.reason,
        "params": {"n": r["n"], "eve": r["eve"], "eve_fraction": r["eve_fraction"],
                   "noise_rate": r.get("noise_rate", 0.0),
                   "sample_fraction": config.SAMPLE_FRACTION, "threshold": config.QBER_THRESHOLD,
                   "min_sample": config.MIN_SAMPLE, "min_key_bits": config.MIN_KEY_BITS},
        "counts": {"sent": r["n"], "sifted": len(r["sifted"]), "sampled": r["sample_size"],
                   "mismatches": r["mismatches"],
                   "key_bits": len(r["alice_key_bits"]) if s.status == ACCEPTED else 0},
        "qber": r["qber"], "qber_threshold": config.QBER_THRESHOLD,
        "leaked_bits": r.get("leaked_bits", 0),
        "amplified_bits": r.get("amplified_bits", len(r["alice_key_bits"]) if s.status == ACCEPTED else 0),
        "reconciled": r.get("reconciled", False),
        "amplified": r.get("amplified", False),
        "auth_ok": r.get("auth_ok", True),
        "auth_error": r.get("auth_error"),
        "auth_tags": r.get("auth_tags", {}),
        "table": bb84.table_rows(r), "sample": bb84.sample_rows(r),
        "fingerprints": s.fingerprints,
        "chat_unlocked": s.status == ACCEPTED,
    }


def eve_view(session_id):
    """What an eavesdropper on the PUBLIC channel could see: bases, sampled bits, ciphertext."""
    s = get_session(session_id)
    r = s.result
    msgs = [{"nonce_hex": m.nonce.hex(), "ciphertext_hex": m.ciphertext.hex(), "tag_hex": m.tag.hex()}
            for m in _MESSAGES.values() if m.session_id == session_id]
    return {
        "session_id": session_id,
        "announced_bases": [{"i": i, "alice": bb84.basis_name(r["a_bases"][i]), "bob": bb84.basis_name(r["b_bases"][i])}
                            for i in range(min(16, r["n"]))],
        "sampled_bits": bb84.sample_rows(r),
        "auth_tags": r.get("auth_tags", {}),
        "leaked_bits_reconciliation": r.get("leaked_bits", 0),
        "ciphertexts": msgs,
        "note": "No key and no unsampled bits are ever sent over the public channel.",
    }


def _keys_for(s, sender):
    if sender not in ("alice", "bob"):
        raise ValueError("sender must be 'alice' or 'bob'")
    return (s.alice_key, s.bob_key) if sender == "alice" else (s.bob_key, s.alice_key)


def send_message(session_id, sender, text):
    s = get_session(session_id)
    if s.status != ACCEPTED:                      # server-side gate, not just a disabled button
        raise SessionNotAccepted("session status is %s; messaging is locked" % s.status)
    if not isinstance(text, str) or not 1 <= len(text) <= config.MAX_MESSAGE_CHARS:
        raise ValueError("message must be 1 to %d characters" % config.MAX_MESSAGE_CHARS)
    send_key, _ = _keys_for(s, sender)
    counter = s.msg_counter
    s.msg_counter += 1
    aad = ("%s|%s|seq=%d" % (s.id, sender, counter)).encode()
    sealed = crypto.encrypt(send_key, text, aad)
    m = Message(id="m_" + secrets.token_hex(16), session_id=s.id, sender=sender,
                nonce=sealed["nonce"], ciphertext=sealed["ciphertext"], tag=sealed["tag"], aad=aad)
    if len(_MESSAGES) >= MAX_STORED_MESSAGES:
        oldest_msg = next(iter(_MESSAGES))
        _MESSAGES.pop(oldest_msg, None)
    _MESSAGES[m.id] = m
    return {"message_id": m.id, "sender": sender, "nonce_hex": m.nonce.hex(),
            "ciphertext_hex": m.ciphertext.hex(), "tag_hex": m.tag.hex()}


def receive_message(message_id, tamper=False):
    try:
        m = _MESSAGES[message_id]
    except KeyError:
        raise NotFound("unknown message")
    s = get_session(m.session_id)
    _, recv_key = _keys_for(s, m.sender)
    ct = bytearray(m.ciphertext)
    if tamper:
        ct[0] ^= 0x01                              # flip one bit of a COPY; stored data unchanged
    try:
        plain = crypto.decrypt(recv_key, m.nonce, bytes(ct), m.tag, m.aad)
    except crypto.AuthenticationError:
        return {"ok": False, "error": "AUTHENTICATION_FAILED"}
    return {"ok": True, "plaintext": plain}
