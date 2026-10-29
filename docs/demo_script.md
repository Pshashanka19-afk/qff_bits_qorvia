# 3-minute demo script (Team Qorvia, Quantum Whisper)

Before you start: `python run.py`, open http://127.0.0.1:5000, press **Skip** on the intro (or let it play, about 8 s).

| Time | Do | Say |
|---|---|---|
| 0:00 | Point at the top banner | "This is a **simulation** of BB84 in Qiskit. It is not a physical quantum link. Eve is simulated by our code and the classical channel is assumed authenticated." |
| 0:20 | Eve OFF, 2048 qubits, press **Start sending message** | "Alice picks random bits and random bases and prepares one qubit each. Bob picks his own bases and measures. We compare bases only and keep about half. We reveal a random 25% to estimate the error rate." |
| 1:00 | Banner turns green | "QBER is 0%, below our 11% threshold, so the rest becomes a 256-bit key with HKDF. Alice's and Bob's fingerprints match, so both derived the same key." |
| 1:15 | Type a message and press Enter | "BB84 only made the key. AES-256-GCM encrypts. Only ciphertext, nonce and tag travel. Bob decrypts with his own copy of the key." |
| 1:40 | Click **Flip 1 bit...** | "One flipped bit and the authentication tag fails. No garbage, no plaintext." |
| 1:55 | Switch Eve ON, press Start | "Now Eve measures every qubit in a random basis. Half the time she guesses wrong, and then Bob errs half the time: 0.5 x 0.5 = 25%." |
| 2:20 | Red banner, chat locked | "QBER is far above 11%, so the session is rejected, no key exists, and the server refuses to send. This is enforced server-side, not only by a disabled button." |
| 2:35 | Open **BB84 Lab** then **Experiment Lab** | "Here is the real table and a measured error rate against the 0.25 x f theory line." |
| 2:50 | Open **Trust & limits** | "What it is not: no photons, no authentication of the classical channel, AES gives computational security, HKDF is a stand-in for privacy amplification." |

Backup: record this run as a 2 to 3 minute screen video and keep it next to the repo link.
