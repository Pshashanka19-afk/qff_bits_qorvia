/* BB84 Lab, Eve's-view panel, circuit drawings and the Experiment Lab chart. */
window.Q = window.Q || {};
Q.lab = (function () {
  const $ = function (id) { return document.getElementById(id); };
  const NS = "http://www.w3.org/2000/svg";
  let current = null, circuitsLoaded = false;

  function pct(x) { return x === null || x === undefined ? "n/a" : (x * 100).toFixed(1) + "%"; }
  function td(tr, text, tag) { const c = document.createElement(tag || "td"); c.textContent = text; tr.appendChild(c); return c; }
  function table(el, headers, rows, rowClass) {
    el.innerHTML = "";
    const head = document.createElement("tr");
    headers.forEach(function (h) { td(head, h, "th"); });
    el.appendChild(head);
    rows.forEach(function (r, i) {
      const tr = document.createElement("tr");
      const cls = rowClass ? rowClass(i) : "";
      if (cls) tr.className = cls;
      r.forEach(function (v) { td(tr, v); });
      el.appendChild(tr);
    });
  }
  function svgEl(name, attrs, text) {
    const e = document.createElementNS(NS, name);
    Object.keys(attrs || {}).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    if (text !== undefined) e.textContent = text;
    return e;
  }

  /* ---------- QBER gauge (0 to 50%) ---------- */
  function gauge(q, thr) {
    const cx = 150, cy = 150, r = 120, MAX = 0.5;
    const pt = function (v, rad) { const a = Math.PI * (1 - Math.min(v, MAX) / MAX); return [cx + rad * Math.cos(a), cy - rad * Math.sin(a)]; };
    const arc = function (v0, v1, color) {
      const p0 = pt(v0, r), p1 = pt(v1, r);
      return svgEl("path", { d: "M" + p0[0] + " " + p0[1] + " A" + r + " " + r + " 0 0 1 " + p1[0] + " " + p1[1], fill: "none", stroke: color, "stroke-width": 16 });
    };
    const s = svgEl("svg", { viewBox: "-50 0 400 190", width: "100%", style: "max-width:380px" });
    s.appendChild(arc(0, thr, "#22c55e"));
    s.appendChild(arc(thr, MAX, "#ef4444"));
    const t0 = pt(thr, r - 22), t1 = pt(thr, r + 14);
    s.appendChild(svgEl("line", { x1: t0[0], y1: t0[1], x2: t1[0], y2: t1[1], stroke: "#fff", "stroke-width": 3 }));
    const tl = pt(thr, r + 28);
    s.appendChild(svgEl("text", { x: tl[0], y: tl[1], fill: "#fff", "font-size": 12, "text-anchor": "middle" }, "threshold " + pct(thr)));
    if (q !== null && q !== undefined) {
      const n = pt(q, r - 30);
      s.appendChild(svgEl("line", { x1: cx, y1: cy, x2: n[0], y2: n[1], stroke: "#e6ecff", "stroke-width": 4, "stroke-linecap": "round" }));
      s.appendChild(svgEl("circle", { cx: cx, cy: cy, r: 8, fill: "#e6ecff" }));
    }
    s.appendChild(svgEl("text", { x: 150, y: 184, fill: q !== null && q > thr ? "#fca5a5" : "#86efac", "font-size": 26, "font-weight": 700, "text-anchor": "middle" }, pct(q)));
    s.appendChild(svgEl("text", { x: 22, y: 168, fill: "#93a0c8", "font-size": 11, "text-anchor": "middle" }, "0%"));
    s.appendChild(svgEl("text", { x: 278, y: 168, fill: "#93a0c8", "font-size": 11, "text-anchor": "middle" }, "50%"));
    return s;
  }

  function render(d) {
    current = d;
    $("lab-empty").hidden = true;
    $("lab-body").hidden = false;
    const kind = d.status === "ACCEPTED" ? "ok" : d.status === "REJECTED_HIGH_QBER" ? "bad" : "warn";
    const ls = $("lab-status");
    ls.className = "status " + kind;
    ls.textContent = d.status.replace(/_/g, " ") + ": " + d.reason;
    $("count-sent").textContent = d.counts.sent;
    $("count-sifted").textContent = d.counts.sifted;
    $("count-sampled").textContent = d.counts.sampled;
    $("count-mismatch").textContent = d.counts.mismatches;
    if ($("count-leaked")) $("count-leaked").textContent = (d.leaked_bits || 0) + " bits";
    if ($("count-amplified")) $("count-amplified").textContent = (d.amplified_bits || d.counts.key_bits || 0) + " bits";
    const g = $("qber-gauge"); g.innerHTML = ""; g.appendChild(gauge(d.qber, d.qber_threshold));
    $("qber-explain").textContent = d.params.eve
      ? "Eve attacked " + Math.round(d.params.eve_fraction * 100) + "% of the qubits. Theory for intercept-resend: about 25% × that fraction (" + pct(0.25 * d.params.eve_fraction) + ")."
      : "No eavesdropper. In this noise-free simulation the expected QBER is 0%.";
    $("fp-alice").textContent = d.fingerprints ? d.fingerprints.alice : "(no key)";
    $("fp-bob").textContent = d.fingerprints ? d.fingerprints.bob : "(no key)";

    const withEve = d.params.eve;
    const heads = ["#", "Alice bit", "Alice basis", "State sent"].concat(withEve ? ["Eve basis", "Eve result"] : [], ["Bob basis", "Bob result", "Bases match?", "Error?"]);
    const rows = d.table.map(function (r) {
      const row = [r.i, r.alice_bit, r.alice_basis, r.state];
      if (withEve) row.push(r.eve_basis === null ? "—" : r.eve_basis, r.eve_bit === null ? "—" : r.eve_bit);
      row.push(r.bob_basis, r.bob_bit, r.match ? "yes" : "no", r.alice_bit === "?" ? "— (key)" : (r.error ? "ERROR" : (r.match ? "ok" : "—")));
      return row;
    });
    table($("protocol-table"), heads, rows, function (i) { const r = d.table[i]; return r.error ? "err" : r.match ? "match" : ""; });
    table($("sample-table"), ["Qubit #", "Alice bit", "Bob bit", "Agree?"],
      d.sample.map(function (r) { return [r.i, r.alice_bit, r.bob_bit, r.error ? "NO" : "yes"]; }),
      function (i) { return d.sample[i].error ? "err" : "match"; });
    $("eve-view").innerHTML = "";
  }

  async function showEveView() {
    const box = $("eve-view");
    if (!current) { box.textContent = "Run a session first."; return; }
    try {
      const v = await Q.api.eveView(current.session_id);
      box.innerHTML = "";
      const p = document.createElement("p"); p.textContent = v.note; box.appendChild(p);
      const t1 = document.createElement("table"); t1.className = "tbl";
      table(t1, ["Qubit #", "Alice announced basis", "Bob announced basis"], v.announced_bases.map(function (r) { return [r.i, r.alice, r.bob]; }));
      const h1 = document.createElement("h4"); h1.textContent = "Announced bases (first 16). Bits are never announced."; box.appendChild(h1); box.appendChild(t1);
      const h2 = document.createElement("h4"); h2.textContent = "Sampled bits (revealed, then discarded)"; box.appendChild(h2);
      const t2 = document.createElement("table"); t2.className = "tbl";
      table(t2, ["Qubit #", "Alice bit", "Bob bit"], v.sampled_bits.map(function (r) { return [r.i, r.alice_bit, r.bob_bit]; }));
      box.appendChild(t2);
      const h3 = document.createElement("h4"); h3.textContent = "Ciphertexts seen (" + v.ciphertexts.length + "): unreadable without the key"; box.appendChild(h3);
      v.ciphertexts.forEach(function (c) {
        const code = document.createElement("div"); const cc = document.createElement("code");
        cc.textContent = "nonce " + c.nonce_hex + "  ct " + c.ciphertext_hex + "  tag " + c.tag_hex; code.appendChild(cc); box.appendChild(code);
      });
      if (v.auth_tags && Object.keys(v.auth_tags).length > 0) {
        const hAuth = document.createElement("h4"); hAuth.textContent = "Classical Channel HMAC-SHA256 Tags (publicly visible, verified with pre-shared key)"; box.appendChild(hAuth);
        Object.keys(v.auth_tags).forEach(function (k) {
          const code = document.createElement("div"); const cc = document.createElement("code");
          cc.textContent = k + ": " + v.auth_tags[k]; code.appendChild(cc); box.appendChild(code);
        });
      }
    } catch (e) { box.textContent = e.message; }
  }

  async function loadCircuits() {
    if (circuitsLoaded) return;
    try {
      const c = await Q.api.circuits();
      const box = $("circuits"); box.innerHTML = "";
      Object.keys(c).forEach(function (k) {
        const t = document.createElement("div"); t.className = "circ-title"; t.textContent = k;
        const pre = document.createElement("pre"); pre.className = "circ"; pre.textContent = c[k];
        box.appendChild(t); box.appendChild(pre);
      });
      circuitsLoaded = true;
    } catch (e) { $("circuits").textContent = e.message; }
  }

  /* ---------- Experiment Lab ---------- */
  function chart(points, n, repeats) {
    const W = 760, H = 400, L = 64, R = 24, T = 24, B = 56, YMAX = 0.30;
    const x = function (f) { return L + f * (W - L - R); };
    const y = function (v) { return H - B - (Math.min(v, YMAX) / YMAX) * (H - T - B); };
    const s = svgEl("svg", { viewBox: "0 0 " + W + " " + H, width: "100%", style: "max-width:820px" });
    for (let v = 0; v <= YMAX + 1e-9; v += 0.05) {
      s.appendChild(svgEl("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: "#25325f" }));
      s.appendChild(svgEl("text", { x: L - 8, y: y(v) + 4, fill: "#93a0c8", "font-size": 12, "text-anchor": "end" }, (v * 100).toFixed(0) + "%"));
    }
    for (let f = 0; f <= 1.001; f += 0.25) {
      s.appendChild(svgEl("text", { x: x(f), y: H - B + 20, fill: "#93a0c8", "font-size": 12, "text-anchor": "middle" }, f.toFixed(2)));
    }
    s.appendChild(svgEl("text", { x: (L + W - R) / 2, y: H - 10, fill: "#c7d2fe", "font-size": 14, "text-anchor": "middle" }, "fraction f of qubits Eve intercepts"));
    s.appendChild(svgEl("text", { x: 16, y: H / 2, fill: "#c7d2fe", "font-size": 14, "text-anchor": "middle", transform: "rotate(-90 16 " + H / 2 + ")" }, "error rate on sifted bits"));
    s.appendChild(svgEl("line", { x1: L, x2: W - R, y1: y(0.11), y2: y(0.11), stroke: "#ef4444", "stroke-dasharray": "6 5" }));
    s.appendChild(svgEl("text", { x: W - R, y: y(0.11) - 6, fill: "#fca5a5", "font-size": 12, "text-anchor": "end" }, "abort threshold 11%"));
    s.appendChild(svgEl("line", { x1: x(0), y1: y(0), x2: x(1), y2: y(0.25), stroke: "#22d3ee", "stroke-width": 2, "stroke-dasharray": "8 6" }));
    const pts = points.map(function (p) { return x(p.f) + "," + y(p.error_rate_sifted_mean); }).join(" ");
    s.appendChild(svgEl("polyline", { points: pts, fill: "none", stroke: "#8b5cf6", "stroke-width": 3 }));
    points.forEach(function (p) {
      const c = svgEl("circle", { cx: x(p.f), cy: y(p.error_rate_sifted_mean), r: 6, fill: "#8b5cf6", stroke: "#fff" });
      c.appendChild(svgEl("title", {}, "f=" + p.f + ", measured " + pct(p.error_rate_sifted_mean) + ", theory " + pct(p.qber_theory)));
      s.appendChild(c);
    });
    s.appendChild(svgEl("text", { x: L + 10, y: T + 8, fill: "#c4b5fd", "font-size": 13 }, "● measured (mean of " + repeats + " run(s), n=" + n + ")"));
    s.appendChild(svgEl("text", { x: L + 10, y: T + 26, fill: "#67e8f9", "font-size": 13 }, "- - theory: 0.25 × f"));
    return s;
  }

  async function runExperiment() {
    const btn = $("btn-run-experiment"), st = $("exp-status");
    btn.disabled = true; st.textContent = "Running real BB84 simulations…";
    try {
      const n = parseInt($("exp-n").value, 10), repeats = parseInt($("exp-repeats").value, 10);
      const nr = $("exp-noise-slider") ? parseInt($("exp-noise-slider").value, 10) / 100 : 0.0;
      const r = await Q.api.experiment({ n: n, repeats: repeats, fractions: [0, 0.25, 0.5, 0.75, 1], noise_rate: nr });
      const box = $("exp-chart"); box.innerHTML = ""; box.appendChild(chart(r.points, r.n, r.repeats));
      table($("exp-table"), ["f (Eve intercepts)", "Measured error rate (sifted)", "Mean sampled QBER", "Combined Theory"],
        r.points.map(function (p) { return [p.f, pct(p.error_rate_sifted_mean), pct(p.qber_sample_mean), pct(p.qber_theory)]; }));
      st.textContent = "Done. Values change every run because everything is random.";
    } catch (e) { st.textContent = e.message; }
    btn.disabled = false;
  }

  function init() {
    $("btn-eve-view").addEventListener("click", showEveView);
    $("btn-run-experiment").addEventListener("click", runExperiment);
    const nSlider = $("exp-noise-slider");
    if (nSlider) {
      nSlider.addEventListener("input", function () {
        $("exp-noise-out").textContent = nSlider.value + "%";
      });
    }
  }
  return { init: init, render: render, loadCircuits: loadCircuits };
})();
