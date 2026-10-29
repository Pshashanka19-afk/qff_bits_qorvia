import pytest
from qorvia import bb84, config


def test_each_state_is_measured_correctly_in_its_own_basis():
    # Right basis -> the result is certain.
    for basis in (bb84.Z, bb84.X):
        for bit in (0, 1):
            circuits = []
            for _ in range(20):
                qc = bb84.prepare(bit, basis)
                bb84.measure_into(qc, basis)
                circuits.append(qc)
            assert set(bb84.run_batch(circuits)) == {bit}


def test_wrong_basis_gives_random_results():
    # Prepared in Z, measured in X -> about 50/50. Both outcomes must appear in 60 shots.
    circuits = []
    for _ in range(60):
        qc = bb84.prepare(0, bb84.Z)
        bb84.measure_into(qc, bb84.X)
        circuits.append(qc)
    assert set(bb84.run_batch(circuits)) == {0, 1}


def test_no_eve_has_zero_errors_and_about_half_sifted():
    r = bb84.run_bb84(1024, eve=False)
    assert r["mismatches"] == 0
    assert r["qber"] == 0.0
    assert 0.40 * 1024 < len(r["sifted"]) < 0.60 * 1024
    assert r["alice_key_bits"] == r["bob_key_bits"]


def test_full_eve_gives_about_25_percent_errors():
    r = bb84.run_bb84(2048, eve=True, eve_fraction=1.0)
    sifted_errors = sum(r["a_bits"][i] != r["b_bits"][i] for i in r["sifted"])
    rate = sifted_errors / len(r["sifted"])
    assert 0.20 < rate < 0.30, rate


def test_partial_eve_scales_with_fraction():
    r = bb84.run_bb84(2048, eve=True, eve_fraction=0.5)
    sifted_errors = sum(r["a_bits"][i] != r["b_bits"][i] for i in r["sifted"])
    rate = sifted_errors / len(r["sifted"])
    assert 0.07 < rate < 0.18, rate          # theory: 0.25 * 0.5 = 0.125


def test_sample_bits_are_removed_from_the_key():
    r = bb84.run_bb84(512, eve=False)
    assert set(r["sample_idx"]).isdisjoint(r["key_idx"])
    assert len(r["sample_idx"]) + len(r["key_idx"]) == len(r["sifted"])


def test_two_runs_differ():
    a, b = bb84.run_bb84(256), bb84.run_bb84(256)
    assert a["a_bits"] != b["a_bits"]


@pytest.mark.parametrize("n", [0, 10, 5000, 100.5, "100", True])
def test_bad_n_is_rejected(n):
    with pytest.raises(ValueError):
        bb84.run_bb84(n)


def test_bad_fraction_is_rejected():
    with pytest.raises(ValueError):
        bb84.run_bb84(128, eve=True, eve_fraction=1.5)


def test_circuit_drawings_exist():
    d = bb84.circuit_drawings()
    assert len(d) == 6 and all(isinstance(v, str) and v for v in d.values())
