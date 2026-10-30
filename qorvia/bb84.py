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
import json
import random
import secrets

from qiskit import QuantumCircuit
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, depolarizing_error, ReadoutError

from . import classical_auth, config
from .eve import choose_basis, choose_intercepts

Z, X = 0, 1
_sim = AerSimulator()
_rng = random.SystemRandom()
_NOISE_SIM_CACHE = {}

_STATE_NAMES = {(0, Z): "|0>", (1, Z): "|1>", (0, X): "|+>", (1, X): "|->"}


def basis_name(basis):
    return "Z" if basis == Z else "X"


def state_name(bit, basis):
    return _STATE_NAMES[(bit, basis)]


# ---------------------------------------------------------------- noise model
def build_noise_model(noise_rate):
    """Build an Aer noise model with 1-qubit depolarizing error and readout error."""
    if not noise_rate or noise_rate <= 0:
        return None
    nm = NoiseModel()
    # Depolarizing error on single-qubit gates (X, H)
    gate_err = depolarizing_error(min(float(noise_rate), 0.75), 1)
    nm.add_all_qubit_quantum_error(gate_err, ["x", "h"])
    # Symmetric readout error on measurement
    nr = min(float(noise_rate), 0.5)
    ro_err = ReadoutError([[1.0 - nr, nr], [nr, 1.0 - nr]])
    nm.add_all_qubit_readout_error(ro_err)
    return nm


def get_simulator(noise_rate=0.0):
    """Return default AerSimulator or cached simulator with noise model."""
    if not config.ENABLE_NOISE_MODEL or not noise_rate or noise_rate <= 0.0:
        return _sim
    key = round(float(noise_rate), 4)
    if key not in _NOISE_SIM_CACHE:
        nm = build_noise_model(key)
        _NOISE_SIM_CACHE[key] = AerSimulator(noise_model=nm)
    return _NOISE_SIM_CACHE[key]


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


def run_batch(circuits, noise_rate=0.0):
    """Run many 1-qubit circuits (shots=1 each) in one Aer call; return list of 0/1 results."""
    if not circuits:
        return []
    sim = get_simulator(noise_rate)
    result = sim.run(circuits, shots=1).result()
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
def run_bb84(n, eve=False, eve_fraction=1.0, noise_rate=0.0, tamper_mitm=None, session_id=None):
    """Run one full BB84 exchange and return everything (for the UI and for the tests).

    Steps: Alice prepares -> (Eve intercepts) -> Bob measures -> sifting -> random sample for QBER.
    The sampled bits are removed from the key because they are revealed publicly.
    Classical communications (bases and sample) are authenticated with HMAC-SHA256.
    """
    if not isinstance(n, int) or isinstance(n, bool) or not config.N_MIN <= n <= config.N_MAX:
        raise ValueError("n must be an integer between %d and %d" % (config.N_MIN, config.N_MAX))
    if not 0.0 <= eve_fraction <= 1.0:
        raise ValueError("eve_fraction must be between 0 and 1")
    if isinstance(noise_rate, bool) or not isinstance(noise_rate, (int, float)) or not 0.0 <= noise_rate <= 1.0:
        raise ValueError("noise_rate must be between 0 and 1")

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
    for i, v in zip(idx_a, run_batch(stage_a, noise_rate=noise_rate)):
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
    b_bits = run_batch(stage_b, noise_rate=noise_rate)

    # Classical authentication tracking
    auth_ok = True
    auth_error = None
    auth_tags = {}

    # Sifting: bases announced publicly (bases only, never bits); authenticated with HMAC
    if config.ENABLE_CLASSICAL_AUTH:
        payload_a, tag_a = classical_auth.sign_bases("alice", a_bases, session_id=session_id, counter=1)
        payload_b, tag_b = classical_auth.sign_bases("bob", b_bases, session_id=session_id, counter=2)
        auth_tags["bases_alice"] = tag_a
        auth_tags["bases_bob"] = tag_b

        # Simulate MITM tampering on basis announcement if requested
        if tamper_mitm and tamper_mitm.get("tamper_bases"):
            # Alter a basis digit while maintaining valid JSON structure
            try:
                bases_list = json.loads(payload_a.decode("utf-8"))
                if bases_list:
                    bases_list[0] = 1 - bases_list[0]
                    payload_a = json.dumps(bases_list, separators=(",", ":")).encode("utf-8")
                else:
                    payload_a = b"[1]"
            except Exception:
                payload_a = b"[1,0]"
        if tamper_mitm and tamper_mitm.get("tamper_tag"):
            tag_a = "0" * len(tag_a)

        ok_a, rec_a_bases = classical_auth.verify_bases("alice", payload_a, tag_a, session_id=session_id, counter=1)
        ok_b, rec_b_bases = classical_auth.verify_bases("bob", payload_b, tag_b, session_id=session_id, counter=2)

        if not (ok_a and ok_b):
            auth_ok = False
            auth_error = "Basis announcement HMAC verification failed (man-in-the-middle detected)"
            rec_a_bases = a_bases
            rec_b_bases = b_bases
    else:
        rec_a_bases = a_bases
        rec_b_bases = b_bases

    sifted = [i for i in range(n) if rec_a_bases[i] == rec_b_bases[i]]

    # Parameter estimation: reveal a random sample of sifted bits and compare
    sample_size = int(round(config.SAMPLE_FRACTION * len(sifted)))
    sample_idx = sorted(_rng.sample(sifted, sample_size)) if sample_size else []
    sample_set = set(sample_idx)
    mismatches = sum(a_bits[i] != b_bits[i] for i in sample_idx)
    qber = (mismatches / sample_size) if sample_size else None

    # Authenticate sample announcement
    if config.ENABLE_CLASSICAL_AUTH and auth_ok and sample_size:
        a_sample_bits = [a_bits[i] for i in sample_idx]
        b_sample_bits = [b_bits[i] for i in sample_idx]
        payload_sa, tag_sa = classical_auth.sign_sample("alice", sample_idx, a_sample_bits, session_id=session_id, counter=3)
        payload_sb, tag_sb = classical_auth.sign_sample("bob", sample_idx, b_sample_bits, session_id=session_id, counter=4)
        auth_tags["sample_alice"] = tag_sa
        auth_tags["sample_bob"] = tag_sb

        # Simulate MITM tampering on sample bits if requested (valid JSON modification)
        if tamper_mitm and tamper_mitm.get("tamper_sample"):
            try:
                s_dict = json.loads(payload_sa.decode("utf-8"))
                if s_dict.get("bits"):
                    s_dict["bits"][0] = 1 - s_dict["bits"][0]
                    payload_sa = json.dumps(s_dict, separators=(",", ":")).encode("utf-8")
            except Exception:
                payload_sa = b'{"idx":[0],"bits":[1]}'

        ok_sa, _, _ = classical_auth.verify_sample("alice", payload_sa, tag_sa, session_id=session_id, counter=3)
        ok_sb, _, _ = classical_auth.verify_sample("bob", payload_sb, tag_sb, session_id=session_id, counter=4)
        if not (ok_sa and ok_sb):
            auth_ok = False
            auth_error = "Sample announcement HMAC verification failed (man-in-the-middle detected)"

    # Remaining sifted bits (sample discarded) are the raw key material
    key_idx = [i for i in sifted if i not in sample_set]

    return {
        "n": n, "eve": eve, "eve_fraction": eve_fraction if eve else 0.0,
        "noise_rate": float(noise_rate),
        "auth_ok": auth_ok, "auth_error": auth_error, "auth_tags": auth_tags,
        "a_bits": a_bits, "a_bases": a_bases, "b_bases": b_bases, "b_bits": b_bits,
        "intercepted": intercepted, "e_bases": e_bases, "e_bits": e_bits,
        "sifted": sifted, "sample_idx": sample_idx, "key_idx": key_idx,
        "sample_size": sample_size, "mismatches": mismatches, "qber": qber,
        "alice_key_bits": [a_bits[i] for i in key_idx],
        "bob_key_bits": [b_bits[i] for i in key_idx],
    }


def table_rows(result, limit=16):
    """First `limit` qubits as dict rows for the protocol table in the UI.

    Only shows bits for sampled indices or non-sifted positions. Key positions
    (sifted but unsampled) are masked with '?' so raw key material never leaks.
    """
    rows = []
    sample_set = set(result.get("sample_idx", []))
    sifted_set = set(result.get("sifted", []))
    key_set = set(result.get("key_idx", [i for i in sifted_set if i not in sample_set]))
    for i in range(min(limit, result["n"])):
        match = result["a_bases"][i] == result["b_bases"][i]
        is_key = i in key_set
        row = {
            "i": i,
            "alice_bit": "?" if is_key else result["a_bits"][i],
            "alice_basis": basis_name(result["a_bases"][i]),
            "state": "?" if is_key else state_name(result["a_bits"][i], result["a_bases"][i]),
            "eve_basis": basis_name(result["e_bases"][i]) if result["intercepted"][i] else None,
            "eve_bit": "?" if is_key else (result["e_bits"][i] if result["intercepted"][i] else None),
            "bob_basis": basis_name(result["b_bases"][i]),
            "bob_bit": "?" if is_key else result["b_bits"][i],
            "match": match,
            "error": None if is_key else bool(match and result["a_bits"][i] != result["b_bits"][i]),
        }
        rows.append(row)
    return rows


def sample_rows(result, limit=16):
    """First `limit` publicly revealed sample bits (these are discarded from the key)."""
    return [{"i": i, "alice_bit": result["a_bits"][i], "bob_bit": result["b_bits"][i],
             "error": result["a_bits"][i] != result["b_bits"][i]}
            for i in result["sample_idx"][:limit]]
