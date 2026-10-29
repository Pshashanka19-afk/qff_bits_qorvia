"""Session logic: runs BB84, decides ACCEPTED / REJECTED / FAILED, and gates messaging.

Rule: messaging works ONLY when status == ACCEPTED (enforced here, on the server side).
Alice encrypts with HER derived key and Bob decrypts with HIS derived key, so successful
decryption is real proof that the two QKD-derived keys match.
Keys never leave this module: public views contain only fingerprints and public data.
"""
import secrets
from dataclasses import dataclass, field
from typing import Optional

from . import bb84, config, crypto, keyderive

ACCEPTED = "ACCEPTED"
REJECTED_HIGH_QBER = "REJECTED_HIGH_QBER"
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


def decide(result):
    """Turn a bb84 result into (status, reason, alice_key, bob_key, fingerprints).

    Order matters. Aborting is always the safe direction, so a high QBER rejects
    even if the sample is small; only a LOW QBER needs a big enough sample to be trusted.
    """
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


def create_session(n=config.N_DEFAULT, eve=False, eve_fraction=1.0):
    result = bb84.run_bb84(n, eve=eve, eve_fraction=eve_fraction)
    status, reason, a_key, b_key, fps = decide(result)
    s = Session(id="s_" + secrets.token_hex(4), status=status, reason=reason, result=result,
                alice_key=a_key, bob_key=b_key, fingerprints=fps)
    _SESSIONS[s.id] = s
    return s


def get_session(session_id):
    try:
        return _SESSIONS[session_id]
    except KeyError:
        raise NotFound("unknown session")


def public_view(s):
    """Everything the browser may see. No keys, no unsampled bits."""
    r = s.result
    return {
        "session_id": s.id, "status": s.status, "reason": s.reason,
        "params": {"n": r["n"], "eve": r["eve"], "eve_fraction": r["eve_fraction"],
                   "sample_fraction": config.SAMPLE_FRACTION, "threshold": config.QBER_THRESHOLD,
                   "min_sample": config.MIN_SAMPLE, "min_key_bits": config.MIN_KEY_BITS},
        "counts": {"sent": r["n"], "sifted": len(r["sifted"]), "sampled": r["sample_size"],
                   "mismatches": r["mismatches"],
                   "key_bits": len(r["key_idx"]) if s.status == ACCEPTED else 0},
        "qber": r["qber"], "qber_threshold": config.QBER_THRESHOLD,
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
    aad = ("%s|%s" % (s.id, sender)).encode()
    sealed = crypto.encrypt(send_key, text, aad)
    m = Message(id="m_" + secrets.token_hex(4), session_id=s.id, sender=sender,
                nonce=sealed["nonce"], ciphertext=sealed["ciphertext"], tag=sealed["tag"], aad=aad)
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
