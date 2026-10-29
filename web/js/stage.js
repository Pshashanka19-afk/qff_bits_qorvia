/* The story stage: runs the real BB84 session through the API, plays the animation,
   and drives Alice, Bob and Eve from the REAL result (accepted / rejected / failed). */
window.Q = window.Q || {};
Q.stage = (function () {
  const $ = function (id) { return document.getElementById(id); };
  const fast = /[?&]fast\b/.test(location.search);
  const STEP_MS = fast ? 30 : 850;
  const sleep = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };

  const CAPS = [
    "Alice picks random bits and random bases (Z or X) and prepares one qubit per bit using X and H gates.",
    "The qubits travel over the quantum channel.",
    "Bob picks his own random bases and measures every qubit.",
    "They announce their bases (never the bits) and keep only positions where the bases matched. About half survive.",
    "They reveal a random 25% of the kept bits and compare them. The mismatch rate is the QBER. Those bits are then discarded.",
    "If the QBER is at most 11%, the remaining bits become a 256-bit key (HKDF). Otherwise the session is rejected.",
  ];
  const EVE_CAP = "Eve measures each qubit in a random basis and sends a fresh qubit on to Bob. Her wrong guesses disturb the states.";

  const S = { session: null, busy: false, unlocked: false, eveTimer: null, typingTimer: null, phoneTimer: null };
  let alice, bob, eve;

  function pose(who, p) { Q.characters.setPose({ alice: alice, bob: bob, eve: eve }[who], p); }
  function setStatus(kind, html) { const b = $("status-banner"); b.className = "status " + kind; b.innerHTML = html; }
  function caption(t) { $("caption").textContent = t; }
  function esc(s) { const d = document.createElement("div"); d.textContent = String(s); return d.innerHTML; }
  function eveOn() { return $("toggle-eve").checked; }
  function pct(x) { return (x * 100).toFixed(1) + "%"; }

  function stepper(i) {
    const items = $("stepper").children;
    for (let k = 0; k < items.length; k++) {
      items[k].className = k < i ? "done" : k === i ? "active" : "";
    }
  }

  function startEveLoop() {
    stopEveLoop();
    if (!eveOn()) return;
    let left = true;
    eve.dataset.loop = "1";
    S.eveTimer = setInterval(function () { pose("eve", left ? "look-left" : "look-right"); left = !left; }, fast ? 40 : 600);
  }
  function stopEveLoop(finalPose) {
    if (S.eveTimer) { clearInterval(S.eveTimer); S.eveTimer = null; }
    if (finalPose) pose("eve", finalPose);
  }

  function flyQubits(withEve, total) {
    const lane = $("qubit-lane");
    const N = withEve ? 18 : 24;
    for (let i = 0; i < N; i++) {
      const d = document.createElement("div");
      d.className = "qdot " + (Math.random() < 0.5 ? "z" : "x");
      d.style.top = 30 + Math.random() * 40 + "%";
      lane.appendChild(d);
      if (!d.animate) { setTimeout(function () { d.remove(); }, total); continue; }
      const hit = "hue-rotate(140deg) drop-shadow(0 0 6px #ef4444)";
      const frames = withEve
        ? [{ left: "4%", offset: 0 }, { left: "46%", offset: 0.5 }, { left: "54%", offset: 0.52, filter: hit }, { left: "94%", offset: 1, filter: hit }]
        : [{ left: "4%" }, { left: "94%" }];
      const a = d.animate(frames, { duration: total, delay: i * (total / (N * 1.5)), easing: "linear", fill: "both" });
      a.onfinish = function () { d.remove(); };
    }
  }

  async function playExchange(withEve) {
    for (let i = 0; i < CAPS.length; i++) {
      stepper(i);
      caption(CAPS[i] + (i === 1 && withEve ? " " + EVE_CAP : ""));
      if (i === 0) { pose("alice", "look-phone"); pose("bob", "idle"); }
      if (i === 1) { pose("alice", "look-user"); flyQubits(withEve, STEP_MS * 2); }
      if (i === 2) { pose("bob", "look-phone"); }
      if (i >= 3) { pose("alice", "look-user"); pose("bob", "look-user"); }
      await sleep(STEP_MS);
    }
    stepper(CAPS.length);
  }

  function miniStats(d) {
    const c = d.counts, box = $("mini-stats");
    box.innerHTML = "";
    const good = d.status === "ACCEPTED";
    const items = [
      ["QBER", d.qber === null ? "n/a" : pct(d.qber), good ? "good" : "badp"],
      ["Threshold", pct(d.qber_threshold), ""],
      ["Sifted", c.sifted, ""], ["Sampled", c.sampled, ""],
      ["Leaked parity", (d.leaked_bits || 0) + " b", ""],
      ["Amplified key", (d.amplified_bits || c.key_bits) + " b", ""],
    ];
    if (d.fingerprints) {
      items.push(["Alice key fp", d.fingerprints.alice, good ? "good" : "badp"]);
      items.push(["Bob key fp", d.fingerprints.bob, good ? "good" : "badp"]);
    }
    items.forEach(function (it) {
      const p = document.createElement("span");
      p.className = "pill " + it[2];
      p.innerHTML = esc(it[0]) + ": <b>" + esc(it[1]) + "</b>";
      box.appendChild(p);
    });
  }

  function setChat(unlocked, kind, note) {
    S.unlocked = unlocked;
    const chat = $("chat");
    chat.className = "chat " + (unlocked ? "unlocked" : kind || "locked");
    $("chat-lock-note").textContent = note;
    $("msg-input").disabled = !unlocked;
    $("btn-send").disabled = !unlocked;
    $("sender-select").disabled = !unlocked;
    if (unlocked) $("msg-input").focus();
  }

  function applyOutcome(d) {
    const stage = $("stage");
    miniStats(d);
    if (d.status === "ACCEPTED") {
      stage.dataset.phase = "accepted";
      setStatus("ok", "KEY ACCEPTED · QBER " + pct(d.qber) + " is within the " + pct(d.qber_threshold) +
        " threshold. Alice and Bob derived matching keys (fingerprint <b>" + esc(d.fingerprints.alice) + "</b>).");
      pose("alice", "look-user"); pose("bob", "look-user");
      stopEveLoop("idle");
      caption("Chat unlocked. Type a message: it is encrypted with AES-256-GCM using the key BB84 just produced.");
      setChat(true, null, "Key accepted. Chat unlocked.");
    } else if (d.status === "REJECTED_HIGH_QBER") {
      stage.dataset.phase = "rejected";
      setStatus("bad", "EAVESDROPPER DETECTED · SESSION REJECTED · " + esc(d.reason) + ". No key was created.");
      pose("alice", "worried"); pose("bob", "worried");
      stopEveLoop("alarm");
      caption("Eve's measurements disturbed the qubits, so Alice and Bob's samples disagree. They discard everything. Messaging stays blocked.");
      setChat(false, "rejected", "Messaging blocked. No key was created. Turn Eve off and press Start to try again.");
    } else if (d.status === "REJECTED_AUTH") {
      stage.dataset.phase = "rejected";
      setStatus("bad", "AUTHENTICATION FAILED · " + esc(d.reason) + ". No key was created.");
      pose("alice", "worried"); pose("bob", "worried");
      stopEveLoop("alarm");
      caption("The classical channel was tampered with (man-in-the-middle). HMAC-SHA256 verification failed. Messaging stays locked.");
      setChat(false, "rejected", "Messaging blocked: classical authentication failed.");
    } else {
      stage.dataset.phase = "failed";
      setStatus("warn", "SESSION FAILED (safe failure) · " + esc(d.reason));
      pose("alice", "worried"); pose("bob", "worried");
      stopEveLoop("idle");
      caption("Not enough trustworthy key material, so no key is used. Try again, ideally with more qubits.");
      setChat(false, "locked", "Chat locked: no key was accepted.");
    }
  }

  async function start() {
    if (S.busy) return;
    S.busy = true;
    $("btn-start").disabled = true;
    $("stage").dataset.phase = "exchanging";
    $("chat-log").innerHTML = "";
    $("mini-stats").innerHTML = "";
    setChat(false, "locked", "Creating key…");
    Q.characters.setPhone(alice, "Alice", ""); Q.characters.setPhone(bob, "Bob", "");
    setStatus("running", "Running BB84 in Qiskit…");
    startEveLoop();
    if (eveOn()) pose("eve", "look-left");

    const body = {
      n: parseInt($("select-n").value, 10),
      eve: eveOn(),
      eve_fraction: parseInt($("slider-eve-fraction").value, 10) / 100,
    };
    let result = null, error = null;
    const req = Q.api.session(body).then(function (d) { result = d; }, function (e) { error = e; });
    await playExchange(body.eve);
    await req;
    if (error || !result) {
      stopEveLoop("idle");
      $("stage").dataset.phase = "idle";
      setStatus("warn", "Could not run the session: " + esc(error ? error.message : "unknown error"));
      pose("alice", "idle"); pose("bob", "idle");
    } else {
      S.session = result;
      Q.lab.render(result);
      applyOutcome(result);
    }
    $("btn-start").disabled = false;
    S.busy = false;
  }

  /* ---- typing reaction: Alice (or Bob) looks at the phone as soon as you type ---- */
  function senderKey() { return $("sender-select").value; }
  function otherKey() { return senderKey() === "alice" ? "bob" : "alice"; }
  function el(who) { return who === "alice" ? alice : bob; }
  function nameOf(who) { return who === "alice" ? "Alice" : "Bob"; }

  function onTyping() {
    if (!S.unlocked || S.busy) return;
    const s = senderKey();
    const text = $("msg-input").value;
    pose(s, "look-phone");
    clearTimeout(S.phoneTimer);
    S.phoneTimer = setTimeout(function () { if (!S.busy) pose(s, "typing"); }, fast ? 20 : 250);
    Q.characters.setPhone(el(s), nameOf(s), text.slice(-70), true);
    clearTimeout(S.typingTimer);
    S.typingTimer = setTimeout(function () { if (!S.busy) { pose(s, "look-phone"); Q.characters.setPhone(el(s), nameOf(s), text.slice(-70), false); } }, fast ? 60 : 900);
  }

  async function flyEnvelope(hex, label) {
    const lane = $("qubit-lane");
    const e = document.createElement("div");
    e.className = "envelope";
    e.textContent = label + " " + hex.slice(0, 14) + "…";
    lane.appendChild(e);
    const rtl = label === "ciphertext" && senderKey() === "bob";
    const dur = fast ? 60 : 1600;
    if (e.animate) {
      const a = e.animate(rtl ? [{ left: "80%" }, { left: "4%" }] : [{ left: "4%" }, { left: "80%" }],
        { duration: dur, easing: "ease-in-out", fill: "both" });
      await new Promise(function (r) { a.onfinish = r; });
    } else { await sleep(dur); }
    e.remove();
  }

  function addCard(sent, rec, sender) {
    const log = $("chat-log");
    const card = document.createElement("div");
    card.className = "msg";
    const recvName = sender === "alice" ? "Bob" : "Alice";
    const head = document.createElement("div"); head.className = "msg-head";
    const b = document.createElement("b"); b.textContent = nameOf(sender) + " → " + recvName;
    const chip = document.createElement("span"); chip.className = "chip " + (rec.ok ? "ok" : "bad");
    chip.textContent = rec.ok ? "Decrypted OK (tag verified)" : "Authentication FAILED";
    head.appendChild(b); head.appendChild(chip); card.appendChild(head);
    function row(k, v, cls) {
      const r = document.createElement("div"); r.className = "row";
      const a = document.createElement("span"); a.textContent = k;
      const c = document.createElement("code"); c.textContent = v; if (cls) c.className = cls;
      r.appendChild(a); r.appendChild(c); card.appendChild(r);
    }
    row("Plaintext (" + recvName + " sees)", rec.ok ? rec.plaintext : "(nothing: decryption refused)", "plain");
    row("Ciphertext (hex)", sent.ciphertext_hex, "ct");
    row("Nonce (12 bytes)", sent.nonce_hex, "nonce");
    row("Auth tag (16 bytes)", sent.tag_hex, "tag");
    const btn = document.createElement("button"); btn.className = "btn tiny tamper-btn"; btn.textContent = "Flip 1 bit of the ciphertext and try to decrypt";
    const out = document.createElement("div"); out.className = "tamper-result";
    btn.addEventListener("click", async function () {
      btn.disabled = true;
      try {
        const r = await Q.api.receive({ message_id: sent.message_id, tamper: true });
        if (r.ok) { out.className = "tamper-result"; out.textContent = "Unexpected: tampered message decrypted."; }
        else {
          out.className = "tamper-result bad";
          out.textContent = "Authentication FAILED: one flipped bit and the GCM tag no longer matches. No plaintext is returned.";
          const rk = sender === "alice" ? "bob" : "alice";
          pose(rk, "worried");
          setTimeout(function () { pose(rk, "smile-phone"); }, fast ? 80 : 1600);
        }
      } catch (e) { out.textContent = e.message; }
      btn.disabled = false;
    });
    card.appendChild(btn); card.appendChild(out);
    log.insertBefore(card, log.firstChild);
  }

  async function send() {
    if (!S.unlocked || S.busy || !S.session) return;
    const text = $("msg-input").value.trim();
    if (!text) return;
    S.busy = true;
    $("btn-send").disabled = true; $("msg-input").disabled = true;
    clearTimeout(S.typingTimer); clearTimeout(S.phoneTimer);
    const s = senderKey(), r = otherKey();
    pose(s, "look-phone");
    Q.characters.setPhone(el(s), nameOf(s), text.slice(-70), false);
    try {
      const sent = await Q.api.send({ session_id: S.session.session_id, sender: s, text: text });
      $("msg-input").value = "";
      caption("Encrypted with AES-256-GCM. Only ciphertext, nonce and tag travel over the public channel.");
      if (eveOn()) startEveLoop();
      await flyEnvelope(sent.ciphertext_hex, "ciphertext");
      stopEveLoop("idle");
      pose(r, "look-phone");
      const rec = await Q.api.receive({ message_id: sent.message_id, tamper: false });
      addCard(sent, rec, s);
      if (rec.ok) {
        pose(r, "smile-phone");
        Q.characters.setPhone(el(r), nameOf(r), rec.plaintext.slice(-70), false);
        pose(s, "look-user");
        caption(nameOf(r) + " decrypted the message with " + (r === "bob" ? "his" : "her") + " own copy of the BB84-derived key. The tag verified.");
      } else {
        pose(r, "worried");
        caption("Decryption refused: authentication failed.");
      }
    } catch (e) {
      if (e.status === 409) {
        setChat(false, "rejected", "The server refused: session is not accepted.");
      }
      setStatus("warn", "Send failed: " + esc(e.message));
    }
    S.busy = false;
    if (S.unlocked) { $("btn-send").disabled = false; $("msg-input").disabled = false; $("msg-input").focus(); }
  }

  function init() {
    alice = $("alice"); bob = $("bob"); eve = $("eve");
    Q.characters.mount(alice, "alice"); Q.characters.mount(bob, "bob"); Q.characters.mount(eve, "eve");
    pose("eve", "idle");
    setChat(false, "locked", "Chat is locked until a key is accepted.");

    $("btn-start").addEventListener("click", start);
    $("btn-send").addEventListener("click", send);
    $("msg-input").addEventListener("input", onTyping);
    $("msg-input").addEventListener("keydown", function (e) {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
    });
    $("sender-select").addEventListener("change", function () {
      pose("alice", "look-user"); pose("bob", "look-user");
    });
    $("toggle-eve").addEventListener("change", function () {
      const on = eveOn();
      document.body.dataset.eve = on ? "on" : "off";
      $("eve-frac-row").hidden = !on;
      pose("eve", "idle");
      caption(on
        ? "Eve is now between Alice and Bob on the quantum channel. She will measure and resend the qubits she attacks."
        : "Eve is off: nobody tampers with the qubits.");
    });
    $("slider-eve-fraction").addEventListener("input", function () {
      $("eve-frac-out").textContent = $("slider-eve-fraction").value + "%";
    });
  }

  return { init: init, STEP_MS: STEP_MS };
})();
