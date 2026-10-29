"""Experiment Lab: how does the measured error rate change with Eve's interception fraction f and channel noise?

Theory:
- Eve intercept-resend on a fraction f of qubits contributes about 0.25 * f to QBER.
- Channel/readout noise contributes baseline error rate.
Together, both raise QBER, showing the fundamental trade-off between false alarm rate and eavesdropper detection.
"""
from . import bb84

MAX_N = 1024          # keep the lab fast
MAX_FRACTIONS = 11
MAX_REPEATS = 10


def run_sweep(n=256, fractions=None, repeats=3, noise_rate=0.0):
    fractions = [0.0, 0.25, 0.5, 0.75, 1.0] if fractions is None else fractions
    if not isinstance(n, int) or isinstance(n, bool) or not bb84.config.N_MIN <= n <= MAX_N:
        raise ValueError("n must be an integer between %d and %d" % (bb84.config.N_MIN, MAX_N))
    if not isinstance(repeats, int) or isinstance(repeats, bool) or not 1 <= repeats <= MAX_REPEATS:
        raise ValueError("repeats must be an integer between 1 and %d" % MAX_REPEATS)
    if (not isinstance(fractions, list) or not 1 <= len(fractions) <= MAX_FRACTIONS or
            any(isinstance(f, bool) or not isinstance(f, (int, float)) or not 0 <= f <= 1 for f in fractions)):
        raise ValueError("fractions must be a list of 1 to %d numbers between 0 and 1" % MAX_FRACTIONS)
    if isinstance(noise_rate, bool) or not isinstance(noise_rate, (int, float)) or not 0.0 <= noise_rate <= 1.0:
        raise ValueError("noise_rate must be a number between 0 and 1")

    points = []
    nr = float(noise_rate)
    for f in fractions:
        sifted_rates, sample_qbers = [], []
        for _ in range(repeats):
            r = bb84.run_bb84(n, eve=f > 0, eve_fraction=float(f), noise_rate=nr)
            if r["sifted"]:
                errs = sum(r["a_bits"][i] != r["b_bits"][i] for i in r["sifted"])
                sifted_rates.append(errs / len(r["sifted"]))
            if r["qber"] is not None:
                sample_qbers.append(r["qber"])

        theory = 0.25 * f + (1.5 * nr if nr > 0 else 0.0)
        points.append({
            "f": f,
            "noise_rate": nr,
            "error_rate_sifted_mean": (sum(sifted_rates) / len(sifted_rates)) if sifted_rates else 0.0,
            "qber_sample_mean": (sum(sample_qbers) / len(sample_qbers)) if sample_qbers else None,
            "qber_theory": min(0.5, theory),
        })
    return {"n": n, "repeats": repeats, "noise_rate": nr, "points": points}
