/* Short, skippable intro (about 7 to 8 seconds). Text and our own drawings only: no photos, no logos. */
window.Q = window.Q || {};
Q.intro = (function () {
  const $ = function (id) { return document.getElementById(id); };
  let skipped = false;
  const sleep = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };

  const PEOPLE = [
    ["Max Planck", "1900"], ["Albert Einstein", "1905"], ["Niels Bohr", "1913"],
    ["Werner Heisenberg", "1927"], ["Erwin Schrödinger", "1926"], ["Paul Dirac", "1928"],
    ["John Bell", "1964"], ["Richard Feynman", "1981"], ["Bennett & Brassard", "1984"],
  ];

  function show(html) { $("intro-stage").innerHTML = html; }

  async function run() {
    const stage = $("intro-stage");
    // 1. many cards at once, appearing fast
    show('<div class="i-title">The people who shaped quantum information</div><div class="i-grid" id="ig"></div>');
    const grid = $("ig");
    PEOPLE.forEach(function (p, i) {
      const c = document.createElement("div"); c.className = "i-card"; c.style.animationDelay = (i * 0.14) + "s";
      const m = document.createElement("div"); m.className = "mono"; m.textContent = p[0].replace("&", " ").split(" ").filter(Boolean).map(function (w) { return w[0]; }).slice(0, 2).join("");
      const n = document.createElement("div"); n.className = "n"; n.textContent = p[0];
      const y = document.createElement("div"); y.className = "y"; y.textContent = p[1];
      c.appendChild(m); c.appendChild(n); c.appendChild(y); grid.appendChild(c);
    });
    await sleep(2300); if (skipped) return;
    // 2. qubit
    show('<svg viewBox="0 0 200 200" width="220"><circle cx="100" cy="100" r="80" fill="none" stroke="#25325f" stroke-width="3"/>' +
      '<g class="spin"><line x1="100" y1="100" x2="100" y2="28" stroke="#22d3ee" stroke-width="5" stroke-linecap="round"/><circle cx="100" cy="26" r="9" fill="#22d3ee"/></g>' +
      '<text x="100" y="16" fill="#e6ecff" font-size="16" text-anchor="middle">|0⟩</text><text x="100" y="196" fill="#e6ecff" font-size="16" text-anchor="middle">|1⟩</text></svg>' +
      '<div class="i-text">The qubit: 0, 1, and combinations of both</div><div class="i-sub">Measuring it forces a single answer.</div>');
    await sleep(1400); if (skipped) return;
    // 3. cat
    show('<svg viewBox="0 0 200 150" width="240"><rect x="26" y="40" width="148" height="92" rx="12" fill="none" stroke="#8b5cf6" stroke-width="4"/>' +
      '<circle cx="100" cy="92" r="26" fill="#cbd5e1"/><path d="M78 78 L84 56 L96 72Z M122 78 L116 56 L104 72Z" fill="#cbd5e1"/>' +
      '<circle cx="90" cy="90" r="3" fill="#0b1020"/><circle cx="110" cy="90" r="3" fill="#0b1020"/><text x="100" y="30" fill="#c4b5fd" font-size="26" text-anchor="middle">?</text></svg>' +
      '<div class="i-text">Schrödinger’s cat</div><div class="i-sub">A famous thought experiment about superposition. It is a metaphor, not how qubits are built.</div>');
    await sleep(1900); if (skipped) return;
    // 4. qiskit
    show('<div class="i-text" style="font-size:30px">Powered by Qiskit</div><div class="i-sub">BB84 key distribution, simulated on AerSimulator</div>');
    await sleep(1000); if (skipped) return;
    // 5. brand
    show('<div class="i-brand">QORVIA</div><div class="i-sub">Quantum Whisper</div>');
    await sleep(1300);
  }

  function finish() {
    const el = $("intro");
    el.classList.add("hide");
    setTimeout(function () { el.style.display = "none"; }, 650);
  }

  function play() {
    if (/[?&](nointro|fast)\b/.test(location.search)) { $("intro").style.display = "none"; return; }
    $("btn-skip-intro").addEventListener("click", function () { skipped = true; finish(); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") { skipped = true; finish(); } });
    run().then(function () { if (!skipped) finish(); });
  }
  return { play: play };
})();
