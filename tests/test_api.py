import json
import pytest
from qorvia.server import app


@pytest.fixture()
def client():
    app.config["TESTING"] = True
    return app.test_client()


def post(client, url, body):
    return client.post(url, json=body)


def test_index_and_config(client):
    assert client.get("/").status_code == 200
    c = client.get("/api/config").get_json()
    assert c["qber_threshold"] == 0.11 and c["min_sample"] == 64


def test_accepted_session_contract(client):
    r = post(client, "/api/session", {"n": 2048, "eve": False})
    assert r.status_code == 200
    d = r.get_json()
    for k in ("session_id", "status", "reason", "params", "counts", "qber", "qber_threshold",
              "table", "sample", "fingerprints", "chat_unlocked"):
        assert k in d
    assert d["status"] == "ACCEPTED" and d["chat_unlocked"] is True
    assert d["fingerprints"]["alice"] == d["fingerprints"]["bob"]
    assert len(d["table"]) == 16 and d["qber"] == 0.0


def test_eve_session_rejected_and_send_returns_409(client):
    d = post(client, "/api/session", {"n": 2048, "eve": True}).get_json()
    assert d["status"] == "REJECTED_HIGH_QBER" and d["chat_unlocked"] is False
    assert d["fingerprints"] is None
    r = post(client, "/api/send", {"session_id": d["session_id"], "sender": "alice", "text": "hi"})
    assert r.status_code == 409 and r.get_json()["error"] == "SESSION_NOT_ACCEPTED"


def test_send_receive_and_tamper(client):
    sid = post(client, "/api/session", {"n": 2048}).get_json()["session_id"]
    sent = post(client, "/api/send", {"session_id": sid, "sender": "alice", "text": "hello Bob"}).get_json()
    assert set(sent) >= {"message_id", "nonce_hex", "ciphertext_hex", "tag_hex"}
    assert "hello" not in json.dumps(sent)
    ok = post(client, "/api/receive", {"message_id": sent["message_id"]}).get_json()
    assert ok == {"ok": True, "plaintext": "hello Bob"}
    bad = post(client, "/api/receive", {"message_id": sent["message_id"], "tamper": True}).get_json()
    assert bad == {"ok": False, "error": "AUTHENTICATION_FAILED"}


@pytest.mark.parametrize("body", [{"n": 10}, {"n": 9999}, {"n": "2048"}, {"n": 2048.5},
                                  {"eve": "yes"}, {"eve": True, "eve_fraction": 2}, {"eve_fraction": "x"}])
def test_session_validation(client, body):
    assert post(client, "/api/session", body).status_code == 400


def test_send_validation_and_404(client):
    sid = post(client, "/api/session", {"n": 2048}).get_json()["session_id"]
    assert post(client, "/api/send", {"session_id": sid, "sender": "alice", "text": ""}).status_code == 400
    assert post(client, "/api/send", {"session_id": sid, "sender": "mallory", "text": "x"}).status_code == 400
    assert post(client, "/api/send", {"session_id": "s_nope", "sender": "alice", "text": "x"}).status_code == 404
    assert post(client, "/api/receive", {"message_id": "m_nope"}).status_code == 404
    assert client.get("/api/eve-view/s_nope").status_code == 404
    assert client.post("/api/session", data="not json", content_type="text/plain").status_code == 400


def test_responses_never_contain_keys(client):
    from qorvia import session
    d = post(client, "/api/session", {"n": 2048}).get_json()
    s = session.get_session(d["session_id"])
    sent = post(client, "/api/send", {"session_id": d["session_id"], "sender": "bob", "text": "x"}).get_json()
    ev = client.get("/api/eve-view/" + d["session_id"]).get_json()
    blob = json.dumps([d, sent, ev])
    assert s.alice_key.hex() not in blob and s.bob_key.hex() not in blob
    assert len(ev["ciphertexts"]) == 1 and "plaintext" not in blob


def test_circuits_endpoint(client):
    assert len(client.get("/api/circuits").get_json()) == 6


def test_experiment_endpoint(client):
    r = post(client, "/api/experiment", {"n": 128, "fractions": [0, 1], "repeats": 1})
    assert r.status_code == 200
    pts = r.get_json()["points"]
    assert pts[0]["error_rate_sifted_mean"] == 0.0
    assert pts[1]["error_rate_sifted_mean"] > pts[0]["error_rate_sifted_mean"]
    assert pts[1]["qber_theory"] == 0.25


@pytest.mark.parametrize("body", [{"n": 5000}, {"fractions": [2]}, {"repeats": 99}, {"fractions": "all"}])
def test_experiment_validation(client, body):
    assert post(client, "/api/experiment", body).status_code == 400


def test_method_not_allowed_returns_json(client):
    r = client.put("/api/session", json={})
    assert r.status_code == 405
    assert r.is_json
    assert r.get_json()["error"] == "METHOD_NOT_ALLOWED"


def test_favicon_endpoint(client):
    r = client.get("/favicon.ico")
    assert r.status_code == 204
