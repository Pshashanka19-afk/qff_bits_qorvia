#  Quantum Whisper (Team Qorvia)
*Turning Quantum Key Distribution into a Resilient Messaging Experience*

**IBM Qiskit Fall Fest 2026, BITS Pilani Goa** · *Problem 2: Quantum Whisper*
* P Shashanka*
** AMC Engineering College**
**team:Qorvia**
**(Solo)**

 **Live Interactive Demo:** [https://qff-bits-qorvia-4.onrender.com](https://qff-bits-qorvia-4.onrender.com)  

---

> ### *"What if the laws of quantum mechanics could guarantee your privacy—even when the wire is tapped, the attacker is listening, and the channel is noisy?"*
>
> - **How do two strangers establish an unbreakable encryption key across an untrusted network without meeting in person?**
> - **Why does an eavesdropper physically corrupt the message simply by the act of observing it?**
> - **And how do you bridge the gap between abstract 1-qubit Qiskit circuits and a practical, crash-proof messaging application?**
>
> **Quantum Whisper** answers these questions by turning a full Qiskit BB84 simulation into an end-to-end authenticated messaging workflow. Built from the ground up with **HMAC-SHA256 classical authentication**, **realistic Qiskit Aer noise modeling**, **adaptive Cascade error reconciliation**, and **2-universal Toeplitz privacy amplification**, it proves that physical laws make better secrets than unproven mathematical assumptions.

>  **Honest Academic Disclaimer:** *This is an educational Qiskit Aer circuit simulation running on classical hardware, not a physical single-photon optical fiber link. See "Security model and limitations".*

![Accepted session with a delivered message](docs/screenshots/s_delivered.png)

## Overview
1. Alice and Bob run BB84 (simulated with Qiskit circuits on AerSimulator).
2. The app estimates the error rate (QBER) from a random sample of the sifted bits.
3. If QBER is above 11% (or the sample or key is too small), the session is rejected or fails safely and messaging is blocked on the server.
4. **Reconciliation & Privacy Amplification (Task C):** Alice and Bob correct bit errors using authenticated Cascade parity search, verify with a 64-bit tag, and compress key bits via universal Toeplitz hashing ($L = N_{raw} - \text{leaked} - \lceil N \cdot h(\text{QBER})\rceil - s$).
5. Derived keys: HKDF-SHA256 turns the amplified bits into a 256-bit AES key. Bob decrypts with his own derived key, verifying matching keys.
6. Messages are encrypted with AES-256-GCM (fresh 12-byte nonce per message). Bob decrypts with **his own** derived key, so a successful decryption proves the two QKD keys match.

BB84 only distributes the key. It does not encrypt anything by itself.

## Quantum computing component
- One 1-qubit Qiskit circuit per qubit, run on `AerSimulator` with a single shot (`qorvia/bb84.py`).
- **Preparation:** `X` for bit 1, then `H` for the X basis. This gives |0>, |1>, |+>, |->.
- **Measurement:** `H` before measuring when Bob (or Eve) chooses the X basis, then a Z measurement.
- **Eve (intercept-resend):** she measures in a random basis with a circuit and prepares a new qubit from her result with another circuit. She can attack a chosen fraction of the qubits.
- **Sifting:** keep positions where Alice's and Bob's bases match (about half). **Sampling:** a random 25% of the sifted bits is revealed and compared, then discarded.

| What | How it is done here | Honest label |
|---|---|---|
| States, gates, measurements | Qiskit circuits on AerSimulator | Quantum simulation on a classical computer |
| Alice's and Bob's bits and bases | Python `secrets` | Classical randomness |
| Measurement outcomes | Simulator's pseudo-random generator | Not true quantum randomness |
| Eve | Code we wrote | Simulated attacker |

### Parameters
`n` = 2048 qubits by default (64 to 4096 allowed) · sample fraction 25% · minimum sample 64 bits · abort threshold 11% · minimum key 256 bits · shots = 1. See `qorvia/config.py`.
The 11% value is a commonly cited asymptotic bound for BB84 (Shor and Preskill, 2000), used here as a demo parameter, **not** a finite-key security proof.

## Experiments
**Hypothesis:** with intercept-resend on a fraction f of the qubits, the error rate on sifted bits is about 0.25 × f (0% with no Eve, 25% with full interception). With k sampled bits, a full attack goes unnoticed with probability (3/4)^k.

**Method:** real BB84 runs at several values of f (Experiment Lab tab, or `python scripts/measure.py`).

**Results from development runs** (Python 3.14.6, Qiskit 2.6.1, Aer 0.18.2; numbers change every run, so re-run and paste your own):

| Run | Status | Sifted | Sample | Mismatches | QBER |
|---|---|---|---|---|---|
| n=2048, no Eve | ACCEPTED | 1032 | 258 | 0 | 0.0% |
| n=2048, Eve attacks all | REJECTED_HIGH_QBER | 990 | 248 | 60 | 24.2% |

| f | Measured (n=512, 3 runs) | Theory 0.25 × f |
|---|---|---|
| 0.00 | 0.0% | 0.0% |
| 0.25 | 5.3% | 6.2% |
| 0.50 | 10.7% | 12.5% |
| 0.75 | 18.2% | 18.8% |
| 1.00 | 22.4% | 25.0% |

![BB84 Lab with Eve](docs/screenshots/s_lab_eve.png)

### Channel Noise Model and False Alarms (Task B)
An optional Qiskit Aer noise model simulates physical channel and measurement imperfections: single-qubit gate depolarizing errors (`X`, `H`) and measurement readout errors, parameterized by `noise_rate` (default `0.0`).

**Key Security Tradeoff:** Honest channel noise and eavesdroppers both raise QBER. The 11% abort threshold is a fundamental engineering tradeoff:
- If threshold is set too low: Honest noisy sessions suffer high false-rejection rates (false alarms).
- If threshold is set too high: Eavesdroppers intercepting a small fraction of qubits can slip through undetected.

**Measured Acceptance Rate vs Channel Noise (Python 3.14.6):**
- **n = 2048**: 0.0% noise: 100% accepted (avg 578b key); 1.0% noise: 100% accepted (avg 423b key); 1.5% noise: 70% accepted (avg 323b key); 2.0% noise: 40% accepted (avg 310b key); ≥ 2.5% noise: 0% accepted (safe abort: L < 256).
- **n = 4096**: 0.0% noise: 100% accepted (avg 1254b key); 1.0% noise: 100% accepted (avg 900b key); 2.0% noise: 100% accepted (avg 582b key); 3.0% noise: 40% accepted (avg 328b key); ≥ 4.0% noise: 0% accepted (safe abort).

Generated plots (in `docs/screenshots/`, generated via `python scripts/generate_noise_plots.py`):
- `plot_qber_vs_noise.png`: QBER scaling with channel noise in an honest session.
- `plot_false_rejection.png`: Full-session false rejection rate vs noise rate (n=2048, 20 trials per point). Shows that while raw QBER crosses 11% around ~7% noise, post-processing privacy amplification requires $L \ge 256$ bits, establishing an operational cutoff around ~2.2% noise for $n=2048$ (~3.5% for $n=4096$).
- `plot_qber_vs_eve_noisy.png`: Additive effect of fixed channel noise (3%) and Eve interception fraction $f$.

## Security model and limitations
**Trust model.** Alice's and Bob's devices are trusted. The quantum channel is untrusted: tampering shows up as errors. The classical channel may be read by Eve, but is authenticated using HMAC-SHA256 (with a demo pre-shared secret; real QKD uses Wegman-Carter) so tampering causes immediate rejection.

**This demo does not provide:**
- Physical photons, fibre, detectors or photon loss. A perfect single-photon source is assumed.
- Protection against detector side channels.
- **Authentication of the classical channel (Task A):** Educational simulation using HMAC-SHA256 with a demo pre-shared secret and session-bound labels. Real QKD requires information-theoretic authentication (Wegman-Carter). If classical messages are altered, verification fails and the session is rejected.
- A finite-key security analysis.
- **Post-Processing Pipeline (Task C):** Educational simulation of standard BB84 post-processing (Cascade error reconciliation with recursive back-tracking, 64-bit verification tag, and universal Toeplitz hash privacy amplification subtracting leaked parity bits and Shannon entropy $N \cdot h(\text{QBER})$). This demonstrates the pipeline conceptually, but is not a full finite-key composable security proof. HKDF-SHA256 is used as the final key derivation step.
- Information-theoretic message security: AES-256-GCM is computationally secure.
- Real eavesdroppers: Eve is simulated by our code.

Safe failure is built in: a high QBER rejects the session even for a small sample (aborting is always safe); a small sample, a short key, or mismatching derived keys fail the session. There is no padding, no fallback key and no key reuse. Keys never leave the server process; the browser only sees fingerprints, nonces, ciphertext and tags.

## Setup and run (Windows PowerShell)
```powershell
cd path\to\qff_bits_qorvia
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest -q          # expect all tests to pass
python run.py                # then open http://127.0.0.1:5000
```
macOS / Linux: `source .venv/bin/activate` instead of the Activate script.

Use the app: Story tab → choose Eve on/off → **Start sending message** → (if accepted) type a message → Enter. Other tabs: **BB84 Lab** (protocol table, QBER gauge, circuits, what Eve can see), **Trust & limits**, **Experiment Lab**.
Add `?fast` to the URL to shorten animations, `?nointro` to skip the intro.

## Project structure
```
qorvia/        Python core: config, bb84, classical_auth, postprocessing, eve, keyderive, crypto, session, experiments, server (Flask routes)
web/           index.html, css/style.css, js/ (api, characters, stage, lab, intro, main)
tests/         pytest suite (BB84, crypto, sessions, API)
scripts/       measure.py (real numbers), generate_noise_plots.py, ui_smoke_test.py
docs/          demo_script.md, screenshots/
```
docs/          demo_script.md, screenshots/
```

## Original work vs third-party
See [NOTES.md](NOTES.md). Libraries: Qiskit, Qiskit Aer, cryptography, Flask, pytest. All illustrations are our own SVG drawings. Code was written with AI assistance and tested by the author (details in NOTES.md).

## References (verify exact details before citing)
BB84 Foundation:
C. H. Bennett and G. Brassard, "Quantum cryptography: Public key distribution and coin tossing," in Proceedings of IEEE International Conference on Computers, Systems and Signal Processing, Bangalore, India, 1984, pp. 175–179.
11% QBER Abort Threshold & Security Proof:
P. W. Shor and J. Preskill, "Simple proof of security of the BB84 quantum key distribution protocol," Physical Review Letters, vol. 85, no. 2, pp. 441–444, 2000. DOI: 10.1103/PhysRevLett.85.441
.
Comprehensive Review on Practical QKD & Intercept-Resend:
N. Gisin, G. Ribordy, W. Tittel, and H. Zbinden, "Quantum cryptography," Reviews of Modern Physics, vol. 74, no. 1, pp. 145–195, 2002. DOI: 10.1103/RevModPhys.74.145
.
Cascade Reconciliation :
G. Brassard and L. Salvail, "Secret-key reconciliation by public discussion," in Advances in Cryptology — EUROCRYPT '93, Lecture Notes in Computer Science, vol. 765, Springer, 1994, pp. 410–423. DOI: 10.1007/3-540-48285-7_35
.
Universal Toeplitz Privacy Amplification:
C. H. Bennett, G. Brassard, C. Crépeau, and U. M. Maurer, "Generalized privacy amplification," IEEE Transactions on Information Theory, vol. 41, no. 6, pp. 1915–1923, 1995. DOI: 10.1109/18.476316
