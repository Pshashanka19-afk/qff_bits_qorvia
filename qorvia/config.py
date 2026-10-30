"""All tunable constants in one place. Judges may ask about each of these."""

N_DEFAULT = 2048          # qubits sent per session
N_MIN = 64                # smallest allowed n
N_MAX = 4096              # largest allowed n

SAMPLE_FRACTION = 0.25    # fraction of sifted bits revealed to estimate QBER (then discarded)
MIN_SAMPLE = 64           # a smaller sample gives too noisy a QBER estimate -> session FAILS
QBER_THRESHOLD = 0.11     # abort above this. Commonly cited asymptotic bound for BB84
                          # (Shor-Preskill 2000). A demo threshold, NOT a finite-key guarantee.
MIN_KEY_BITS = 256        # minimum remaining key bits before key derivation (AES-256)

KEY_BYTES = 32            # AES-256
NONCE_BYTES = 12          # AES-GCM nonce
TAG_BYTES = 16            # AES-GCM authentication tag
HKDF_INFO = b"qorvia-whisper-v1"   # context label bound into the derived key

MAX_MESSAGE_CHARS = 500

# ----------------- Task A: Classical Channel Authentication -----------------
# Educational simulation of authenticated classical channel using HMAC-SHA256.
# Real QKD uses information-theoretic authentication (Wegman-Carter) with a securely provisioned key.
# Here we read from QORVIA_AUTH_SECRET or generate a secure per-run random key.
import os
import secrets

ENABLE_CLASSICAL_AUTH = True
_env_secret = os.environ.get("QORVIA_AUTH_SECRET")
AUTH_SECRET = _env_secret.encode("utf-8") if _env_secret else secrets.token_bytes(32)

# ----------------- Task B: Noise Model -----------------
# Depolarizing + readout noise on AerSimulator
ENABLE_NOISE_MODEL = True
NOISE_RATE = 0.0          # default 0.0 (noise-free simulation)

# ----------------- Task C: Error Correction & Privacy Amplification --------
# Parity-search reconciliation (Cascade-style) and Toeplitz universal hashing
ENABLE_RECONCILIATION = True
ENABLE_PRIVACY_AMPLIFICATION = True
SECURITY_MARGIN = 32      # safety margin in bits for privacy amplification
