# NOTES: original work vs third-party (required by the submission rules)

## Written during the hackathon (29-31 Oct 2026)
- Python core in `qorvia/`:
  - `bb84.py`: BB84 simulation using Qiskit single-qubit circuits on AerSimulator with depolarizing and readout noise models.
  - `classical_auth.py`: HMAC-SHA256 classical channel authentication with session-id and counter binding (Task A).
  - `postprocessing.py`: Cascade error reconciliation with recursive back-tracking, 64-bit verification tag, and 2-universal Toeplitz privacy amplification (Task C).
  - `config.py`: Centralized protocol, noise, threshold, and post-processing constants.
  - `eve.py`: Intercept-resend attack model and basis selection.
  - `keyderive.py`: HKDF-SHA256 key derivation with distinct contexts for AES key and key fingerprints.
  - `crypto.py`: AES-256-GCM authenticated encryption and decryption.
  - `session.py`: Session lifecycle management, 128-bit session IDs, replay-protected AAD, and server-side encryption gate.
  - `server.py`: Flask REST API routes, 405 JSON error handling, and favicon route.
  - `experiments.py`: Automated sweeps over Eve fractions and channel noise rates.
- Tests in `tests/`:
  - `test_bb84.py`: State preparation, basis measurements, and sifting mechanics.
  - `test_crypto.py`: AES-256-GCM authentication tag verification and tampering refusal.
  - `test_session.py`: Session states, server-side lock, and key masking in public views.
  - `test_api.py`: REST endpoint contracts and telemetry.
  - `test_classical_auth.py`: MITM basis/sample tampering detection, constant-time verification, and valid JSON tampering.
  - `test_noise_model.py`: Aer noise model behavior and parameter sweeps.
  - `test_postprocessing.py`: Cascade 200-case convergence, Toeplitz GF(2) rank/balance, and 64-bit verification tag residual error catch.
  - `test_task_c_e2e.py`: End-to-end reconciliation, privacy amplification, and authenticated messaging on noisy channels.
- Web interface in `web/` (HTML, CSS, JavaScript, SVG characters, intro, charts, noise slider, stats).
- Scripts and docs in `scripts/` (`measure.py`, `generate_noise_plots.py`, `ui_smoke_test.py`) and `docs/`.

## Author Work vs. AI Assistance (Honest Disclosure)
- **Author (Solo Participant):**
  - Project architecture, protocol design choices (BB84, AES-256-GCM, Cascade, Toeplitz).
  - Test specifications, parameter calibration (n=2048, 11% threshold, 25% sampling).
  - UI/UX layout, character animations, Experiment Lab design, and pitch script.
  - Code review, debugging, running all automated tests, and GitHub repository management.
- **AI Assistant:**
  - Assisted in scaffolding boilerplate code, drafting Qiskit circuit routines, implementing mathematical algorithms (Toeplitz GF(2) matrix multiplication, binary search bisection), formatting test cases, and refining documentation.

## Third-party libraries (not our code)
- Qiskit 2.6.1 and Qiskit Aer 0.18.2 (IBM)
- cryptography 50.0.2 (PyCA)
- Flask 3.1.3 (Pallets)
- pytest 9.2.0
- matplotlib 3.11.2
- numpy 2.5.4
- Optional for UI tests only: Playwright

## Pre-existing code from earlier projects
- None. The repository was initialized from scratch for the IBM Qiskit Fall Fest 2026 hackathon.
