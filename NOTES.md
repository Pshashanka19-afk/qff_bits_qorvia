# NOTES: original work vs third-party (required by the submission rules)

**Fill in / confirm before submitting. Be exact; judges read this.**

## Written during the hackathon (29-31 Oct 2026)
- Python core in `qorvia/` (BB84 simulation, Eve, key derivation, AES-GCM wrapper, session logic, API, experiments)
- Tests in `tests/`
- Web interface in `web/` (HTML, CSS, JavaScript, SVG characters, intro, charts)
- Scripts and docs in `scripts/` and `docs/`

## AI assistance (disclose honestly)
- Code and documents in this repository were produced with the help of an AI assistant (Claude, by Anthropic) and then run and tested by the author.
- The author should be able to explain every module. Edit this line to describe how you reviewed and changed the code.

## Third-party libraries (not our code)
- Qiskit and Qiskit Aer (IBM), cryptography (PyCA), Flask (Pallets), pytest
- Optional for UI tests only: Playwright

## Pre-existing code from earlier projects
- None used. (If you add any, for example an intro animation from another project, list it here and in the README.)

## Third-party design assets
- None. All illustrations (Alice, Bob, Eve, qubit, cat) are our own simple SVG drawings. No photos, no logos.
- If you restyle with Google Stitch, list the generated layout here as a tool-generated asset.

## Ideas and protocols (credited, not code)
- BB84: Bennett and Brassard (1984)
- ~11% asymptotic QBER bound: Shor and Preskill (2000)
