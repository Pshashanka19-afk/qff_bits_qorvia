"""Experiment Lab: how does the measured error rate change with Eve's interception fraction f?

Theory (intercept-resend on a fraction f of qubits): error rate on sifted bits = 0.25 * f.
We run real BB84 simulations at several f values and report what was MEASURED next to the theory line.
"""
from . import bb84

MAX_N = 1024          # keep the lab fast
MAX_FRACTIONS = 11
MAX_REPEATS = 5


def run_sweep(n=256, fractions=None, repeats=3):
    fractions = [0.0, 0.25, 0.5, 0.75, 1.0] if fractions is None else fractions
    if not isinstance(n, int) or isinstance(n, bool) or not bb84.config.N_MIN <= n <= MAX_N:
        raise ValueError("n must be an integer between %d and %d" % (bb84.config.N_MIN, MAX_N))
    if not isinstance(repeats, int) or isinstance(repeats, bool) or not 1 <= repeats <= MAX_REPEATS:
        raise ValueError("repeats must be an integer between 1 and %d" % MAX_REPEATS)
    if (not isinstance(fractions, list) or not 1 <= len(fractions) <= MAX_FRACTIONS or
            any(isinstance(f, bool) or not isinstance(f, (int, float)) or not 0 <= f <= 1 for f in fractions)):
        raise ValueError("fractions must be a list of 1 to %d numbers between 0 and 1" % MAX_FRACTIONS)

    points = []
    for f in fractions:
        sifted_rates, sample_qbers = [], []
        for _ in range(repeats):
            r = bb84.run_bb84(n, eve=f > 0, eve_fraction=float(f))
            errs = sum(r["a_bits"][i] != r["b_bits"][i] for i in r["sifted"])
            sifted_rates.append(errs / len(r["sifted"]))
            if r["qber"] is not None:
                sample_qbers.append(r["qber"])
        points.append({
            "f": f,
            "error_rate_sifted_mean": sum(sifted_rates) / len(sifted_rates),
            "qber_sample_mean": (sum(sample_qbers) / len(sample_qbers)) if sample_qbers else None,
            "qber_theory": 0.25 * f,
        })
    return {"n": n, "repeats": repeats, "points": points}
