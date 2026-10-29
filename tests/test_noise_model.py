"""Tests for Task B: Aer noise model (depolarizing + readout errors)."""
import pytest
from qorvia import bb84, config, experiments, session


def test_noise_rate_zero_unchanged():
    """noise_rate=0.0 produces identical behavior to noise-free simulation (0 errors without Eve)."""
    r = bb84.run_bb84(n=1024, eve=False, noise_rate=0.0)
    assert r["mismatches"] == 0
    assert r["qber"] == 0.0
    assert r["alice_key_bits"] == r["bob_key_bits"]


def test_moderate_noise_without_eve_has_qber_above_zero_below_threshold():
    """Moderate noise (e.g. 0.02) causes some errors, but QBER remains below 11% threshold."""
    r = bb84.run_bb84(n=2048, eve=False, noise_rate=0.02)
    assert r["qber"] is not None
    assert 0.0 < r["qber"] < config.QBER_THRESHOLD


def test_high_noise_causes_false_rejection():
    """High channel noise (> 0.10) pushes QBER past 11%, causing honest session rejection."""
    s = session.create_session(n=2048, eve=False, noise_rate=0.12)
    assert s.status == session.REJECTED_HIGH_QBER
    assert s.result["qber"] > config.QBER_THRESHOLD
    assert s.alice_key is None
    assert s.bob_key is None


def test_experiment_sweep_with_noise():
    """Experiment sweep correctly tracks noise rate and combines with Eve."""
    res = experiments.run_sweep(n=256, fractions=[0.0, 0.5, 1.0], repeats=2, noise_rate=0.03)
    assert res["noise_rate"] == 0.03
    p0 = res["points"][0]
    # At f=0, error rate should be greater than 0 due to noise
    assert p0["error_rate_sifted_mean"] > 0.0


@pytest.mark.parametrize("bad_noise", [-0.1, 1.5, "fast", True])
def test_invalid_noise_rate_raises(bad_noise):
    with pytest.raises(ValueError):
        bb84.run_bb84(256, noise_rate=bad_noise)

