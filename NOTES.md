# NOTES: original work vs third-party (required by the submission rules)

**Fill in / confirm before submitting. Be exact; judges read this.**

## Written during the hackathon (29-31 Oct 2026)
- Python core in `qorvia/`:
  - `bb84.py`: BB84 simulation with AerSimulator and depolarizing/readout noise model
  - `classical_auth.py`: HMAC-SHA256 classical channel authentication (Task A)
  - `postprocessing.py`: Cascade binary parity reconciliation and 2-universal Toeplitz privacy amplification (Task C)
  - `config.py`, `eve.py`, `keyderive.py`, `crypto.py`, `session.py`, `server.py`, `experiments.py`
- Tests in `tests/`:
  - `test_bb84.py`, `test_crypto.py`, `test_session.py`, `test_api.py`
  - `test_classical_auth.py`: MITM basis/sample tampering detection
  - `test_noise_model.py`: Aer noise model behavior and false rejection testing
  - `test_postprocessing.py`, `test_task_c_e2e.py`: error correction, verification, and privacy amplification
- Web interface in `web/` (HTML, CSS, JavaScript, SVG characters, intro, charts, noise slider, stats)
- Scripts and docs in `scripts/` (`measure.py`, `generate_noise_plots.py`, `ui_smoke_test.py`) and `docs/`

## AI assistance (disclose honestly)
- Code and documents in this repository were produced with the help of an AI assistant and then run, reviewed, and tested by the author.

## Third-party libraries (not our code)
- Qiskit and Qiskit Aer (IBM), cryptography (PyCA), Flask (Pallets), pytest, matplotlib, numpy
- Optional for UI tests only: Playwright

## Pre-existing code from earlier projects
- None used.

## Third-party design assets
- None. All illustrations (Alice, Bob, Eve, qubit, cat) are our own simple SVG drawings. No photos, no logos.

## Ideas and protocols (credited, not code)
- BB84: Bennett and Brassard (1984)
- ~11% asymptotic QBER bound: Shor and Preskill (2000)
- Cascade reconciliation protocol: Brassard and Salvail (1993)
- Universal Toeplitz hashing for Privacy Amplification: Bennett, Brassard, Robert (1988)
