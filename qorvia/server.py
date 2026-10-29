"""Flask routes only. All logic lives in the other modules. No keys are ever returned."""
import os

from flask import Flask, jsonify, request, send_from_directory

from . import bb84, config, experiments, session

WEB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
app = Flask(__name__, static_folder=WEB_DIR, static_url_path="/static-web")


def _body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("request body must be a JSON object")
    return data


@app.errorhandler(ValueError)
def _bad_request(e):
    return jsonify({"error": "BAD_REQUEST", "message": str(e)}), 400


@app.errorhandler(session.NotFound)
def _not_found(e):
    return jsonify({"error": "NOT_FOUND", "message": str(e)}), 404


@app.errorhandler(session.SessionNotAccepted)
def _locked(e):
    return jsonify({"error": "SESSION_NOT_ACCEPTED", "message": str(e)}), 409


@app.get("/")
def index():
    return send_from_directory(WEB_DIR, "index.html")


@app.get("/web/<path:filename>")
def web_files(filename):
    return send_from_directory(WEB_DIR, filename)


@app.get("/api/config")
def api_config():
    return jsonify({
        "n_default": config.N_DEFAULT, "n_min": config.N_MIN, "n_max": config.N_MAX,
        "sample_fraction": config.SAMPLE_FRACTION, "min_sample": config.MIN_SAMPLE,
        "qber_threshold": config.QBER_THRESHOLD, "min_key_bits": config.MIN_KEY_BITS,
        "max_message_chars": config.MAX_MESSAGE_CHARS,
    })


@app.post("/api/session")
def api_session():
    d = _body()
    n = d.get("n", config.N_DEFAULT)
    eve = d.get("eve", False)
    frac = d.get("eve_fraction", 1.0)
    if not isinstance(eve, bool):
        raise ValueError("eve must be true or false")
    if isinstance(frac, bool) or not isinstance(frac, (int, float)):
        raise ValueError("eve_fraction must be a number between 0 and 1")
    s = session.create_session(n, eve=eve, eve_fraction=float(frac))
    return jsonify(session.public_view(s))


@app.post("/api/send")
def api_send():
    d = _body()
    sid, sender, text = d.get("session_id"), d.get("sender"), d.get("text")
    if not isinstance(sid, str) or not isinstance(sender, str):
        raise ValueError("session_id and sender must be strings")
    return jsonify(session.send_message(sid, sender, text))


@app.post("/api/receive")
def api_receive():
    d = _body()
    mid, tamper = d.get("message_id"), d.get("tamper", False)
    if not isinstance(mid, str) or not isinstance(tamper, bool):
        raise ValueError("message_id must be a string and tamper a boolean")
    return jsonify(session.receive_message(mid, tamper=tamper))


@app.get("/api/eve-view/<session_id>")
def api_eve_view(session_id):
    return jsonify(session.eve_view(session_id))


@app.get("/api/circuits")
def api_circuits():
    return jsonify(bb84.circuit_drawings())


@app.post("/api/experiment")
def api_experiment():
    d = _body()
    return jsonify(experiments.run_sweep(d.get("n", 256), d.get("fractions"), d.get("repeats", 3)))
