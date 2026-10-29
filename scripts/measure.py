"""Print real measured results for the README (run from the repo root:  python scripts/measure.py).
Everything here is a real Qiskit simulation; numbers change each run.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qorvia import bb84, config, experiments, session

print("== One session each, n = 2048 (Clean Channel) ==")
for eve in (False, True):
    s = session.create_session(2048, eve=eve)
    r = s.result
    print("Eve %-3s | status %-20s | sifted %4d | sample %3d | mismatches %3d | QBER %5.1f%% | key bits %d | Auth: %s"
          % ("on" if eve else "off", s.status, len(r["sifted"]), r["sample_size"], r["mismatches"], r["qber"] * 100,
             len(r["key_idx"]) if s.status == session.ACCEPTED else 0, "OK" if r.get("auth_ok") else "FAIL"))

print("\n== Channel Noise Sweep: Honest Session (No Eve), n = 1024 ==")
print("Noise Rate   Status               QBER    Key Accepted?")
for nr in (0.0, 0.02, 0.05, 0.08, 0.12):
    s = session.create_session(1024, eve=False, noise_rate=nr)
    r = s.result
    accepted = "YES" if s.status == session.ACCEPTED else "NO (Aborted)"
    print("%5.1f%%       %-20s %5.1f%%  %s" % (nr * 100, s.status, r["qber"] * 100 if r["qber"] is not None else 0, accepted))

print("\n== Sweep: Eve interception fraction f under clean vs 3% noise (n = 512, 3 runs) ==")
out_clean = experiments.run_sweep(512, [0, 0.25, 0.5, 0.75, 1.0], 3, noise_rate=0.0)
out_noisy = experiments.run_sweep(512, [0, 0.25, 0.5, 0.75, 1.0], 3, noise_rate=0.03)

print("f     clean measured   noisy measured(3%)   theory")
for p_c, p_n in zip(out_clean["points"], out_noisy["points"]):
    print("%.2f  %6.1f%%          %6.1f%%              %5.1f%%" %
          (p_c["f"], p_c["error_rate_sifted_mean"] * 100,
           p_n["error_rate_sifted_mean"] * 100,
           p_c["qber_theory"] * 100))
