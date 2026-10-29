"""Eve's random choices for the intercept-resend attack.

The actual quantum work (measure, then re-prepare) is done with Qiskit circuits in bb84.py.
This file only decides WHICH qubits Eve attacks and WHICH basis she guesses.
Eve is simulated: she is code we wrote, not a real attacker.
"""
import random
import secrets

_rng = random.SystemRandom()


def choose_intercepts(n, fraction):
    """Return a list of n booleans: True means Eve attacks that qubit.
    fraction=1.0 -> she attacks every qubit. fraction=0.5 -> about half."""
    if not 0.0 <= fraction <= 1.0:
        raise ValueError("eve_fraction must be between 0 and 1")
    return [_rng.random() < fraction for _ in range(n)]


def choose_basis():
    """Eve cannot know Alice's basis, so she guesses: 0 = Z, 1 = X."""
    return secrets.randbelow(2)
