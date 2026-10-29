"""BB84 quantum key distribution, simulated with Qiskit circuits on AerSimulator.

Conventions
-----------
basis: 0 = Z basis (states |0>, |1>), 1 = X basis (states |+>, |->)
bit:   0 or 1

How each quantum step becomes a circuit (ONE circuit per qubit, shots=1):
  prepare(bit, basis):   X gate if bit == 1, then H gate if basis == X
  measure_into(qc, b):   H gate first if b == X (measuring in X = H then Z-measure), then measure
Eve (intercept-resend): measure Alice's qubit in a random basis, then PREPARE a new qubit
  in the state she saw and send that on to Bob.

What is simulated: the quantum states and measurements (by Aer, a classical program).
What is NOT real: no photons, no fibre, no detectors. Randomness of Alice/Bob/Eve choices
comes from the OS (secrets); measurement outcomes come from the simulator's pseudo-random generator.
"""
import random
import secrets

from qiskit import QuantumCircuit
from qiskit_aer import AerSimulator

from . import config
from .eve import choose_basis, choose_intercepts

Z, X = 0, 1
_sim = AerSimulator()
_rng = random.SystemRandom()

_STATE_NAMES = {(0, Z): "|0>", (1, Z): "|1>", (0, X): "|+>", (1, X): "|->"}


def basis_name(basis):
    return "Z" if basis == Z else "X"


def state_name(bit, basis):
    return _STATE_NAMES[(bit, basis)]


# ---------------------------------------------------------------- circuits
def prepare(bit, basis):
    """Alice's state preparation: a 1-qubit circuit holding |0>, |1>, |+> or |->."""
    qc = QuantumCircuit(1, 1)
    if bit:
        qc.x(0)       # |0> -> |1>
    if basis == X:
        qc.h(0)       # |0> -> |+>,  |1> -> |->
    return qc


def measure_into(qc, basis):
    """Measure qubit 0 in the given basis. Qiskit only measures in Z,
    so measuring in X means applying H first."""
    if basis == X:
        qc.h(0)
    qc.measure(0, 0)
    return qc


def run_batch(circuits):
    """Run many 1-qubit circuits (shots=1 each) in one Aer call; return list of 0/1 results."""
    if not circuits:
        return []
    result = _sim.run(circuits, shots=1).result()
    return [int(next(iter(result.get_counts(i)))) for i in range(len(circuits))]


def circuit_drawings():
    """Text drawings of the four preparation circuits and the X-basis measurement, for the UI."""
    out = {}
    for bit, basis in [(0, Z), (1, Z), (0, X), (1, X)]:
        label = "prepare " + state_name(bit, basis) + ("  (no gates: |0> is the starting state)" if (bit, basis) == (0, Z) else "")
        out[label] = str(prepare(bit, basis).draw(output="text"))
    out["measure in X basis"] = str(measure_into(QuantumCircuit(1, 1), X).draw(output="text"))
    out["measure in Z basis"] = str(measure_into(QuantumCircuit(1, 1), Z).draw(output="text"))
    return out


# ---------------------------------------------------------------- protocol
def run_bb84(n, eve=False, eve_fraction=1.0):
    """Run one full BB84 exchange and return everything (for the UI and for the tests).

    Steps: Alice prepares -> (Eve intercepts) -> Bob measures -> sifting -> random sample for QBER.
    The sampled bits are removed from the key because they are revealed publicly.
    """
    if not isinstance(n, int) or isinstance(n, bool) or not config.N_MIN <= n <= config.N_MAX:
        raise ValueError("n must be an integer between %d and %d" % (config.N_MIN, config.N_MAX))
    if not 0.0 <= eve_fraction <= 1.0:
        raise ValueError("eve_fraction must be between 0 and 1")

    rbit = lambda: secrets.randbelow(2)
    a_bits = [rbit() for _ in range(n)]
    a_bases = [rbit() for _ in range(n)]
    b_bases = [rbit() for _ in range(n)]

    intercepted = choose_intercepts(n, eve_fraction) if eve else [False] * n
    e_bases = [choose_basis() if intercepted[i] else None for i in range(n)]
    e_bits = [None] * n

    # Stage A: Eve measures the qubits she attacks (Alice's qubit collapses here).
    stage_a, idx_a = [], []
    for i in range(n):
        if intercepted[i]:
            qc = prepare(a_bits[i], a_bases[i])
            measure_into(qc, e_bases[i])
            stage_a.append(qc)
            idx_a.append(i)
    for i, v in zip(idx_a, run_batch(stage_a)):
        e_bits[i] = v

    # Stage B: the qubit that reaches Bob is Alice's (untouched) or Eve's re-prepared one.
    stage_b = []
    for i in range(n):
        if intercepted[i]:
            qc = prepare(e_bits[i], e_bases[i])      # Eve resends what she measured
        else:
            qc = prepare(a_bits[i], a_bases[i])      # qubit travels unmodified
        measure_into(qc, b_bases[i])                 # Bob measures in HIS basis
        stage_b.append(qc)
    b_bits = run_batch(stage_b)

    # Sifting: bases are announced publicly (bases only, never bits); keep matching positions.
    sifted = [i for i in range(n) if a_bases[i] == b_bases[i]]

    # Parameter estimation: reveal a random sample of sifted bits and compare.
    sample_size = int(round(config.SAMPLE_FRACTION * len(sifted)))
    sample_idx = sorted(_rng.sample(sifted, sample_size))
    sample_set = set(sample_idx)
    mismatches = sum(a_bits[i] != b_bits[i] for i in sample_idx)
    qber = (mismatches / sample_size) if sample_size else None

    # Remaining sifted bits (sample discarded) are the raw key material.
    key_idx = [i for i in sifted if i not in sample_set]

    return {
        "n": n, "eve": eve, "eve_fraction": eve_fraction if eve else 0.0,
        "a_bits": a_bits, "a_bases": a_bases, "b_bases": b_bases, "b_bits": b_bits,
        "intercepted": intercepted, "e_bases": e_bases, "e_bits": e_bits,
        "sifted": sifted, "sample_idx": sample_idx, "key_idx": key_idx,
        "sample_size": sample_size, "mismatches": mismatches, "qber": qber,
        "alice_key_bits": [a_bits[i] for i in key_idx],
        "bob_key_bits": [b_bits[i] for i in key_idx],
    }


def table_rows(result, limit=16):
    """First `limit` qubits as dict rows for the protocol table in the UI."""
    rows = []
    for i in range(min(limit, result["n"])):
        match = result["a_bases"][i] == result["b_bases"][i]
        row = {
            "i": i,
            "alice_bit": result["a_bits"][i],
            "alice_basis": basis_name(result["a_bases"][i]),
            "state": state_name(result["a_bits"][i], result["a_bases"][i]),
            "eve_basis": basis_name(result["e_bases"][i]) if result["intercepted"][i] else None,
            "eve_bit": result["e_bits"][i] if result["intercepted"][i] else None,
            "bob_basis": basis_name(result["b_bases"][i]),
            "bob_bit": result["b_bits"][i],
            "match": match,
            "error": bool(match and result["a_bits"][i] != result["b_bits"][i]),
        }
        rows.append(row)
    return rows


def sample_rows(result, limit=16):
    """First `limit` publicly revealed sample bits (these are discarded from the key)."""
    return [{"i": i, "alice_bit": result["a_bits"][i], "bob_bit": result["b_bits"][i],
             "error": result["a_bits"][i] != result["b_bits"][i]}
            for i in result["sample_idx"][:limit]]
