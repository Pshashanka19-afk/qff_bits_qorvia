"""Final acceptance check: starts the app itself, runs API checks, stops the app."""
import json, os, subprocess, sys, time, urllib.request, urllib.error

BASE = "http://127.0.0.1:5000"
results = []

def check(name, ok, info=""):
    results.append(bool(ok))
    print(("PASS  " if ok else "FAIL  ") + name + (("  | " + str(info)) if info != "" else ""))

def call(method, path, body=None, raw=None):
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")

def J(t):
    try: return json.loads(t)
    except Exception: return None

def up():
    try:
        urllib.request.urlopen(BASE + "/api/config", timeout=2); return True
    except Exception:
        return False

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if up():
    print("A server is already running on port 5000. Stop it first, then rerun."); sys.exit(2)
proc = subprocess.Popen([sys.executable, "run.py"], cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(60):
        if up(): break
        time.sleep(0.5)
    else:
        print("Server did not start"); sys.exit(1)

    c, t = call("GET", "/api/config"); cfg = J(t) or {}
    check("config endpoint", c == 200, "threshold=%s min_sample=%s" % (cfg.get("qber_threshold"), cfg.get("min_sample")))
    check("config does not expose a secret", "secret" not in t.lower())

    # --- clean session
    c, t = call("POST", "/api/session", {"n": 2048, "eve": False}); s = J(t) or {}
    check("no Eve: ACCEPTED", c == 200 and s.get("status") == "ACCEPTED", "%s qber=%s key_bits=%s" % (s.get("status"), s.get("qber"), (s.get("counts") or {}).get("key_bits")))
    fp = s.get("fingerprints") or {}
    check("fingerprints match", fp.get("alice") and fp.get("alice") == fp.get("bob"), fp)
    sampled = {r["i"] for r in s.get("sample", [])}
    leaks = [r["i"] for r in s.get("table", []) if r.get("match") and r["i"] not in sampled
             and (r.get("alice_bit") in (0, 1) and not isinstance(r.get("alice_bit"), str))]
    check("no raw key bits in lab table (key-bit leak fixed)", not leaks, "leaking rows: %s" % leaks)
    blob = t.lower()
    check("no key material names in session response", "alice_key" not in blob and "bob_key" not in blob)
    sid = s.get("session_id")

    # --- messaging
    msg = "Hello Bob, test message"
    c, t = call("POST", "/api/send", {"session_id": sid, "sender": "alice", "text": msg}); m = J(t) or {}
    check("send returns ciphertext", c == 200 and msg not in t and m.get("ciphertext_hex"), "HTTP %s" % c)
    c, t = call("POST", "/api/receive", {"message_id": m.get("message_id")}); r = J(t) or {}
    check("Bob decrypts exact plaintext", r.get("ok") is True and r.get("plaintext") == msg)
    c, t = call("POST", "/api/receive", {"message_id": m.get("message_id"), "tamper": True}); r = J(t) or {}
    check("tampered ciphertext refused", r.get("ok") is False and "AUTH" in str(r.get("error")), r)
    c, t = call("POST", "/api/receive", {"message_id": m.get("message_id")}); r = J(t) or {}
    check("original still decrypts after tamper demo (no replay lock-out)", r.get("ok") is True)
    c, t = call("POST", "/api/receive", {"message_id": m.get("message_id")}); r = J(t) or {}
    check("decrypt works repeatedly", r.get("ok") is True)
    c, t = call("POST", "/api/send", {"session_id": sid, "sender": "bob", "text": "Hi Alice \u2728"}); m2 = J(t) or {}
    c2, t2 = call("POST", "/api/receive", {"message_id": m2.get("message_id")}); r2 = J(t2) or {}
    check("Bob to Alice with unicode", c == 200 and r2.get("ok") is True)
    c, t = call("GET", "/api/eve-view/" + str(sid)); ev = t.lower()
    check("eve-view has no plaintext or key names", msg.lower() not in ev and "alice_key" not in ev and "bob_key" not in ev)

    # --- Eve
    c, t = call("POST", "/api/session", {"n": 2048, "eve": True, "eve_fraction": 1.0}); e = J(t) or {}
    check("Eve 100%: rejected", e.get("status") == "REJECTED_HIGH_QBER", "%s qber=%s" % (e.get("status"), e.get("qber")))
    c, t = call("POST", "/api/send", {"session_id": e.get("session_id"), "sender": "alice", "text": "x"})
    check("send after rejection is HTTP 409", c == 409, "HTTP %s" % c)
    for f in (0.3, 0.5):
        c, t = call("POST", "/api/session", {"n": 2048, "eve": True, "eve_fraction": f}); x = J(t) or {}
        print("INFO  Eve %d%%: status=%s qber=%s" % (int(f * 100), x.get("status"), x.get("qber")))

    # --- bad input: must be 4xx, never 5xx
    bad = [("n=10", {"n": 10}), ("n as text", {"n": "2048"}), ("n=4097", {"n": 4097}),
           ("eve=yes", {"eve": "yes"}), ("eve_fraction=2", {"eve": True, "eve_fraction": 2})]
    for name, body in bad:
        c, t = call("POST", "/api/session", body); check("bad input " + name + " -> 400", c == 400, "HTTP %s" % c)
    c, t = call("POST", "/api/session", raw=b"not json"); check("garbage body -> 400", c == 400, "HTTP %s" % c)
    c, t = call("POST", "/api/send", {"session_id": sid, "sender": "alice", "text": ""}); check("empty message -> 400", c == 400)
    c, t = call("POST", "/api/send", {"session_id": sid, "sender": "alice", "text": "x" * 501}); check("501-char message -> 400", c == 400)
    c, t = call("POST", "/api/send", {"session_id": "s_nope", "sender": "alice", "text": "x"}); check("unknown session -> 404", c == 404)
    c, t = call("POST", "/api/receive", {"message_id": "m_nope"}); check("unknown message -> 404", c == 404)

    # --- reliability
    ok_clean = sum(1 for _ in range(10) if (J(call("POST", "/api/session", {"n": 2048})[1]) or {}).get("status") == "ACCEPTED")
    check("10 clean sessions all ACCEPTED", ok_clean == 10, "%d/10" % ok_clean)
    ok_eve = sum(1 for _ in range(10) if (J(call("POST", "/api/session", {"n": 2048, "eve": True})[1]) or {}).get("status") == "REJECTED_HIGH_QBER")
    check("10 Eve-100% sessions all REJECTED", ok_eve == 10, "%d/10" % ok_eve)

    # --- noise (informational)
    for nr in (0.01, 0.02, 0.03):
        stat = [(J(call("POST", "/api/session", {"n": 2048, "noise_rate": nr})[1]) or {}).get("status") for _ in range(5)]
        print("INFO  noise %.2f, 5 sessions: %s" % (nr, stat))
finally:
    proc.terminate()

passed = sum(results); failed = len(results) - passed
print("\nSUMMARY: %d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
