"""Print real measured results for the README (run from the repo root:  python scripts/measure.py).
Everything here is a real Qiskit simulation; numbers change each run."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qorvia import bb84, experiments, session

print("== One session each, n = 2048 ==")
for eve in (False, True):
    s = session.create_session(2048, eve=eve)
    r = s.result
    print("Eve %-3s | status %-20s | sifted %4d | sample %3d | mismatches %3d | QBER %5.1f%% | key bits %d"
          % ("on" if eve else "off", s.status, len(r["sifted"]), r["sample_size"], r["mismatches"], r["qber"] * 100,
             len(r["key_idx"]) if s.status == session.ACCEPTED else 0))

print("\n== Sweep: Eve interception fraction f (n = 512, 3 runs per point) ==")
out = experiments.run_sweep(512, [0, 0.25, 0.5, 0.75, 1.0], 3)
print("f     measured(sifted)   theory(0.25*f)")
for p in out["points"]:
    print("%.2f  %6.1f%%            %5.1f%%" % (p["f"], p["error_rate_sifted_mean"] * 100, p["qber_theory"] * 100))
