import json
import pytest
from qorvia import config, session


def test_no_eve_session_is_accepted_and_keys_match():
    s = session.create_session(2048, eve=False)
    assert s.status == session.ACCEPTED, s.reason
    assert s.alice_key == s.bob_key and len(s.alice_key) == 32
    assert s.fingerprints["alice"] == s.fingerprints["bob"]
    assert session.public_view(s)["counts"]["key_bits"] >= config.MIN_KEY_BITS


def test_full_eve_session_is_rejected_and_chat_locked():
    s = session.create_session(2048, eve=True, eve_fraction=1.0)
    assert s.status == session.REJECTED_HIGH_QBER
    assert s.alice_key is None and s.bob_key is None
    with pytest.raises(session.SessionNotAccepted):
        session.send_message(s.id, "alice", "should not send")


def test_small_n_fails_safely_without_eve():
    s = session.create_session(256, eve=False)
    assert s.status == session.FAILED_INSUFFICIENT
    with pytest.raises(session.SessionNotAccepted):
        session.send_message(s.id, "alice", "nope")


def test_small_n_with_eve_still_rejects():
    s = session.create_session(256, eve=True, eve_fraction=1.0)
    assert s.status in (session.REJECTED_HIGH_QBER, session.FAILED_INSUFFICIENT)
    assert s.alice_key is None and s.bob_key is None


def test_message_round_trip_both_directions():
    s = session.create_session(2048)
    assert s.status == session.ACCEPTED
    for sender in ("alice", "bob"):
        sent = session.send_message(s.id, sender, "hello from " + sender)
        assert sent["ciphertext_hex"] != "hello from " + sender
        got = session.receive_message(sent["message_id"])
        assert got == {"ok": True, "plaintext": "hello from " + sender}


def test_tamper_is_detected_and_stored_message_unchanged():
    s = session.create_session(2048)
    sent = session.send_message(s.id, "alice", "secret")
    assert session.receive_message(sent["message_id"], tamper=True) == {"ok": False, "error": "AUTHENTICATION_FAILED"}
    assert session.receive_message(sent["message_id"])["ok"] is True


def test_fresh_nonce_per_message():
    s = session.create_session(2048)
    a = session.send_message(s.id, "alice", "same")
    b = session.send_message(s.id, "alice", "same")
    assert a["nonce_hex"] != b["nonce_hex"] and a["ciphertext_hex"] != b["ciphertext_hex"]


def test_new_session_new_key_and_cross_session_decrypt_fails():
    s1, s2 = session.create_session(2048), session.create_session(2048)
    assert s1.alice_key != s2.alice_key
    sent = session.send_message(s1.id, "alice", "for session one")
    msg = session._MESSAGES[sent["message_id"]]
    from qorvia import crypto
    with pytest.raises(crypto.AuthenticationError):
        crypto.decrypt(s2.bob_key, msg.nonce, msg.ciphertext, msg.tag, msg.aad)


def test_bad_inputs():
    s = session.create_session(2048)
    for bad in ("", "x" * 501, None):
        with pytest.raises(ValueError):
            session.send_message(s.id, "alice", bad)
    with pytest.raises(ValueError):
        session.send_message(s.id, "mallory", "hi")
    with pytest.raises(session.NotFound):
        session.send_message("s_unknown", "alice", "hi")
    with pytest.raises(session.NotFound):
        session.receive_message("m_unknown")


def test_public_views_never_contain_key_material():
    s = session.create_session(2048)
    session.send_message(s.id, "alice", "hi")
    blob = json.dumps(session.public_view(s)) + json.dumps(session.eve_view(s.id))
    assert s.alice_key.hex() not in blob and s.bob_key.hex() not in blob
    assert "alice_key" not in blob and "bob_key" not in blob


def test_no_table_row_at_key_index_contains_a_bit():
    s = session.create_session(2048)
    pv = session.public_view(s)
    table = pv["table"]
    key_indices = set(s.result["key_idx"])
    for row in table:
        if row["i"] in key_indices:
            assert row["alice_bit"] == "?"
            assert row["bob_bit"] == "?"
            assert row["state"] == "?"
            assert row["eve_bit"] in (None, "?")
            assert row["error"] is None


def test_key_mismatch_is_caught():
    # Craft a result with a clean sample but one differing key bit (e.g. partial interception).
    a = [0, 1] * 200
    b = list(a); b[5] ^= 1
    result = {"qber": 0.0, "sample_size": 100, "alice_key_bits": a, "bob_key_bits": b}
    status, reason, ak, bk, fps = session.decide(result)
    assert status == session.FAILED_KEY_MISMATCH and ak is None and bk is None
    assert fps["alice"] != fps["bob"]
