"""Tests for Pre-registration 6's key, loaders, selection rule and test script.

Written while the sweep is still running, so none of them can be shaped by the
result.
"""
from __future__ import annotations

import gzip
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
KEY = ROOT / "results" / "cliff_key.json.gz"


def _key():
    if not KEY.exists():
        pytest.skip("cliff key not built in this tree")
    with gzip.open(KEY, "rt") as fh:
        return json.load(fh)


def test_the_name_is_wired_into_ground_truth():
    """A mask that groundtruth does not know about is silently never read, so
    the arm would score nothing and look merely empty rather than broken."""
    from molsanity.data.cliff import NAME
    from molsanity.data.groundtruth import has_ground_truth

    assert has_ground_truth(NAME)


def test_the_key_obeys_every_pre_registered_threshold():
    """The thresholds were fixed at a7334a3 before the key existed. This checks
    the built key against them, so a later edit to the builder cannot quietly
    relax one."""
    K = _key()
    assert K["min_log_gap"] == 1.0
    assert K["max_diff_atoms"] == 3
    for _t, d in K["targets"].items():
        for p in d.get("pairs", []):
            assert p["gap"] >= 1.0
            assert len(p["a"]["atoms"]) <= 3
            assert len(p["b"]["atoms"]) <= 3
            assert p["a"]["smiles"] != p["b"]["smiles"]


def test_more_potent_agrees_with_the_recorded_potencies():
    """The selection rule reads `more_potent`. If it disagreed with y, every
    retained pair would be the ones the model got WRONG, and the result would
    invert without anything looking broken."""
    K = _key()
    for _t, d in K["targets"].items():
        for p in d.get("pairs", []):
            expected = "a" if p["a"]["y"] > p["b"]["y"] else "b"
            assert p["more_potent"] == expected


def test_the_key_is_per_pair_and_never_unioned():
    """The feasibility probe unioned a compound's differing atoms across every
    pair it appeared in, which inflates the key. The pre-registration rules
    that out for the test. A compound in several pairs must therefore be able
    to carry DIFFERENT atoms in different pairs."""
    K = _key()
    seen: dict[str, set] = {}
    varied = 0
    for _t, d in K["targets"].items():
        for p in d.get("pairs", []):
            for side in ("a", "b"):
                s, atoms = p[side]["smiles"], tuple(p[side]["atoms"])
                if s in seen and atoms not in seen[s]:
                    varied += 1
                seen.setdefault(s, set()).add(atoms)
    assert varied > 0, (
        "no compound carries different atoms in different pairs; the key looks "
        "unioned rather than per-pair")


def test_the_selection_rule_keeps_everything_and_nothing_at_the_extremes():
    """A rule that cannot distinguish a perfect model from an inverted one is
    not a selection rule."""
    from molsanity.data.cliff import retained_pairs

    pairs = [{"a": 0, "b": 1, "more_potent": "a", "gap": 1.5},
             {"a": 2, "b": 3, "more_potent": "b", "gap": 2.0}]
    perfect = {0: 9.0, 1: 7.0, 2: 7.0, 3: 9.0}
    inverted = {k: -v for k, v in perfect.items()}
    assert len(retained_pairs(pairs, perfect)) == 2
    assert len(retained_pairs(pairs, inverted)) == 0
    # A missing or NaN prediction must drop the pair, not crash and not pass.
    assert len(retained_pairs(pairs, {0: 9.0, 1: 7.0})) == 1
    assert len(retained_pairs(pairs, {**perfect, 1: float("nan")})) == 1


def test_a_negative_relationship_is_not_rescued_by_the_one_tailed_halving():
    """The pre-registered test is one-tailed positive. Halving a two-tailed p
    for a NEGATIVE rho would report a wrong-signed effect as near-significant,
    which is the most dangerous arithmetic slip available here."""
    d = tempfile.mkdtemp()
    for i in range(20):
        # signal drops as localisation RISES: the opposite of the hypothesis
        for split, f, g in (("random", 0.9, 0.5),
                            ("scaffold", 0.9 - i * 0.02, 0.5 + i * 0.02)):
            json.dump({"target": "T", "backbone": f"B{i}", "attributor": "A",
                       "split": split,
                       "aggregate": {"fidelity_ratio": {"mean": f},
                                     "gt_auroc": {"mean": g}},
                       "selection": {"pairs_total": 100, "pairs_retained": 80,
                                     "median_gap_all": 1.3,
                                     "median_gap_retained": 1.3}},
                      open(os.path.join(d, f"T__B{i}__A__{split}.json"), "w"))
    out = os.path.join(d, "res.json")
    subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "cliff_test.py"),
                    "--run-dir", d, "--json", out], check=True,
                   capture_output=True)
    r = json.load(open(out))
    assert r["rho"] < 0
    assert r["p_one_tailed"] > 0.5, (
        "a negative rho produced a small one-tailed p; the halving is applied "
        "in the wrong direction")
    assert r["outcome"] == "not_confirmed"


def test_the_ordering_floor_is_declared_not_inferred():
    """Amendment 1 makes ordering accuracy a primary diagnostic and fixes a
    floor. A floor derived from the observed accuracies would be chosen for its
    result."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "cliff_test", ROOT / "scripts" / "cliff_test.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["cliff_test"] = m
    spec.loader.exec_module(m)
    assert m.ORDERING_FLOOR == 0.55
    assert m.CHANCE == 0.5
    assert m.MIN_ARMS == 12
    prereg = (ROOT / "results" / "PREREGISTRATION_cliff.md").read_text()
    assert "0.55" in prereg, (
        "the floor lives in code but is not declared in the "
        "pre-registration; a threshold only in code is not pre-registered")
