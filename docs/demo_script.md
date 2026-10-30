# 3-Minute Hackathon Demo Script (Team Qorvia · Quantum Whisper)

### Setup Before You Start
1. Start the server:
   ```powershell
   python run.py
   ```
2. Open in your browser:
   **[https://qff-bits-qorvia-4.onrender.com/?fast](https://qff-bits-qorvia-4.onrender.com/?fast)** (or locally: `http://127.0.0.1:5000/?fast`)  *(The `?fast` parameter ensures snappy animations so you don't waste precious pitch time).*
3. Press **Skip ▸** on the intro to jump straight to the stage.

---

### The Pitch Walkthrough (Step-by-Step)

| Time | Action | What to Say to the Judges |
|---|---|---|
| **0:00 - 0:25** | Point at top banner & Alice/Bob stage | "Hello judges. We built **Quantum Whisper**, a functional encrypted messaging app integrated with a **Qiskit quantum key distribution (BB84)** simulation. This is an honest educational simulation on Qiskit's `AerSimulator`. Alice and Bob do not share keys over the internet; they generate them by preparing and measuring single-qubit quantum states." |
| **0:25 - 0:50** | Ensure Eve is **OFF**, click **Start sending message** | "Alice encodes random bits in Z and X bases using Pauli-X and Hadamard gates. Bob measures in his own random bases. They publicly compare bases (sifting), keeping ~50% of qubits, and reveal a 25% random sample to check for eavesdropping." |
| **0:50 - 1:10** | Green banner appears: `KEY ACCEPTED` | "QBER is 0% (well below our 11% abort threshold). Our post-processing pipeline uses **Cascade parity search reconciliation** to correct any errors, **universal Toeplitz hashing** for privacy amplification, and HKDF-SHA256 to derive a 256-bit AES key. Both key fingerprints match!" |
| **1:10 - 1:30** | Type `"Hello Bob, encrypted with our quantum-derived key!"` and press Enter | "BB84 only creates the key; it doesn't encrypt the message. The message itself is encrypted using **AES-256-GCM**. Only the ciphertext, unique 12-byte nonce, and 16-byte authentication tag travel across the network. Bob decrypts with his own derived key." |
| **1:30 - 1:45** | Click **"Flip 1 bit of the ciphertext and try to decrypt"** | "Watch what happens if an attacker tampers with the ciphertext in transit: I click 'Flip 1 bit', and because we use authenticated encryption (AES-GCM), the 16-byte tag check fails. The engine safely refuses decryption—no plaintext or corrupted garbage is leaked." |
| **1:45 - 2:15** | Toggle **Eve ON (100%)**, click **Start sending message** | "Now let's simulate an eavesdropper. Eve intercepts the quantum channel and measures in random bases. Because of quantum state collapse and the No-Cloning theorem, her wrong guesses disturb the qubits. Bob's error rate jumps to ~25%." |
| **2:15 - 2:30** | Red banner appears: `EAVESDROPPER DETECTED` | "QBER is ~25%, far above the 11% Shor-Preskill threshold. Alice and Bob abort the session, discard all bits, and the chat remains locked. This is enforced strictly on the server side." |
| **2:30 - 2:50** | Switch to **BB84 Lab** tab | "In the BB84 Lab, judges can inspect the actual Qiskit circuit text drawings, the exact protocol table showing basis matches, and the HMAC-SHA256 authentication tags (using a demo pre-shared secret; real QKD uses Wegman-Carter) that protect our classical channel against Man-in-the-Middle attacks." |
| **2:50 - 3:00** | Switch to **Experiment Lab** tab & conclude | "In the Experiment Lab, we have an interactive Qiskit Aer noise model with depolarizing and readout errors, showing the real-world tradeoff between false alarms and eavesdropper detection. We have an extensive automated test suite verifying protocol execution. Thank you!" |
|
---

### Fast Answers to Tough Questions
* **"Why not real quantum hardware?"** ➔ *"QKD requires transmitting flying photons over physical optical fibre between Alice and Bob, not running stationary qubits in a dilution refrigerator. We simulate the exact quantum physics using Qiskit circuits on Aer."*
* **"Why AES-GCM instead of One-Time Pad?"** ➔ *"An OTP requires key length equal to message length. AES-256-GCM provides standard computational security, efficiency, and crucial cryptographic integrity verification via authentication tags."*
* **"Did you authenticate the classical channel?"** ➔ *"Yes, we simulated classical authentication with HMAC-SHA256 using a demo pre-shared secret across basis announcements, samples, and parities (real QKD uses Wegman-Carter). Any tampering causes immediate session rejection."*
