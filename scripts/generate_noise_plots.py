"""Generate three research-grade plots demonstrating the Qiskit Aer noise model,
false rejection rates, and eavesdropper detection tradeoffs under channel noise.

Outputs saved to docs/screenshots/:
(a) plot_qber_vs_noise.png       - QBER vs noise rate (no Eve)
(b) plot_false_rejection.png     - Honest session false rejection rate vs noise rate (25 trials/point)
(c) plot_qber_vs_eve_noisy.png   - QBER vs Eve fraction f at fixed noise (0.03) vs theory
"""
import os
import sys

# Crucial for headless execution on Windows without Tkinter issues
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

from qorvia import bb84, config, experiments, session

OUT_DIR = os.path.join(ROOT_DIR, "docs", "screenshots")
os.makedirs(OUT_DIR, exist_ok=True)


def plot_a_qber_vs_noise():
    print("Generating Plot (a): QBER vs Noise Rate (no Eve)...")
    noise_rates = [0.0, 0.01, 0.02, 0.03, 0.05, 0.07, 0.09, 0.11, 0.13]
    repeats = 3
    n = 512
    mean_qbers = []

    for nr in noise_rates:
        qbers = []
        for _ in range(repeats):
            r = bb84.run_bb84(n, eve=False, noise_rate=nr)
            if r["qber"] is not None:
                qbers.append(r["qber"])
        mean_qbers.append(float(np.mean(qbers)) if qbers else 0.0)

    plt.figure(figsize=(8, 4.8), dpi=150)
    plt.plot(np.array(noise_rates) * 100, np.array(mean_qbers) * 100, "o-", color="#6366f1", linewidth=2.5, markersize=7, label="Measured QBER (mean)")
    plt.axhline(y=config.QBER_THRESHOLD * 100, color="#ef4444", linestyle="--", linewidth=2, label=f"Abort Threshold ({config.QBER_THRESHOLD*100:.0f}%)")
    plt.title("QBER vs Channel Noise Rate (Aer Depolarizing + Readout, No Eve)", fontsize=13, fontweight="bold")
    plt.xlabel("Channel Noise Rate (%)", fontsize=11)
    plt.ylabel("Measured QBER (%)", fontsize=11)
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend(frameon=True)
    plt.tight_layout()
    path = os.path.join(OUT_DIR, "plot_qber_vs_noise.png")
    plt.savefig(path)
    plt.close()
    print(f"Saved: {path}")


def plot_b_false_rejection():
    print("Generating Plot (b): Full-Session False Rejection Rate vs Noise Rate (20 trials/pt, n=2048)...")
    noise_rates = [0.0, 0.005, 0.01, 0.015, 0.02, 0.025, 0.03, 0.04, 0.06]
    trials_per_point = 20
    n = 2048
    full_rejection_rates = []
    qber_abort_rates = []

    for nr in noise_rates:
        rejections = 0
        qber_aborts = 0
        for _ in range(trials_per_point):
            s = session.create_session(n=n, eve=False, noise_rate=nr)
            if s.status != session.ACCEPTED:
                rejections += 1
            if s.result.get("qber") is not None and s.result["qber"] > config.QBER_THRESHOLD:
                qber_aborts += 1
        full_rejection_rates.append(rejections / trials_per_point)
        qber_abort_rates.append(qber_aborts / trials_per_point)

    plt.figure(figsize=(8, 4.8), dpi=150)
    plt.plot(np.array(noise_rates) * 100, np.array(full_rejection_rates) * 100, "s-", color="#f43f5e", linewidth=2.5, markersize=7, label="Full Session Rejection (L < 256 or Abort)")
    plt.plot(np.array(noise_rates) * 100, np.array(qber_abort_rates) * 100, "o--", color="#6366f1", linewidth=2, markersize=6, label="QBER > 11% Abort Only")
    plt.axvline(x=2.2, color="#f59e0b", linestyle=":", linewidth=2, label="Post-Processing Cutoff (~2.2% at n=2048)")
    plt.title("Honest Session Rejection vs Channel Noise (n=2048, 20 trials/pt)", fontsize=13, fontweight="bold")
    plt.xlabel("Channel Noise Rate (%)", fontsize=11)
    plt.ylabel("Session Rejection Rate (%)", fontsize=11)
    plt.ylim(-5, 105)
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend(frameon=True)
    plt.tight_layout()
    path = os.path.join(OUT_DIR, "plot_false_rejection.png")
    plt.savefig(path)
    plt.close()
    print(f"Saved: {path}")


def plot_c_qber_vs_eve_noisy():
    print("Generating Plot (c): QBER vs Eve Fraction at Fixed Noise (3%)...")
    fixed_noise = 0.03
    n = 512
    fractions = [0.0, 0.25, 0.5, 0.75, 1.0]
    out = experiments.run_sweep(n, fractions=fractions, repeats=3, noise_rate=fixed_noise)

    f_vals = [p["f"] for p in out["points"]]
    measured = [p["error_rate_sifted_mean"] * 100 for p in out["points"]]
    theory = [p["qber_theory"] * 100 for p in out["points"]]

    plt.figure(figsize=(8, 4.8), dpi=150)
    plt.plot(f_vals, measured, "o-", color="#8b5cf6", linewidth=2.5, markersize=7, label=f"Measured (Noise={fixed_noise*100:.0f}%)")
    plt.plot(f_vals, theory, "--", color="#06b6d4", linewidth=2, label="Combined Theory (0.25f + baseline)")
    plt.axhline(y=config.QBER_THRESHOLD * 100, color="#ef4444", linestyle="--", linewidth=1.8, label=f"Abort Threshold ({config.QBER_THRESHOLD*100:.0f}%)")
    plt.title(f"QBER vs Eve Interception Fraction f with Channel Noise ({fixed_noise*100:.0f}%)", fontsize=13, fontweight="bold")
    plt.xlabel("Eve Interception Fraction f", fontsize=11)
    plt.ylabel("Error Rate on Sifted Bits (%)", fontsize=11)
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend(frameon=True)
    plt.tight_layout()
    path = os.path.join(OUT_DIR, "plot_qber_vs_eve_noisy.png")
    plt.savefig(path)
    plt.close()
    print(f"Saved: {path}")


if __name__ == "__main__":
    plot_a_qber_vs_noise()
    plot_b_false_rejection()
    plot_c_qber_vs_eve_noisy()
    print("All plots generated successfully.")
