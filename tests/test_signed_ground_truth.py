"""The first signed per-atom target in this audit, and the checks it needs.

Every other correctness statistic asks where a rationale is. This one asks
which way each atom pushes the prediction, which is only answerable against a
target that carries a sign. Crippen's atomic logP scheme provides one, and its
whole claim to being a ground truth rests on exact additivity: the per-atom
contributions must sum to the molecule's logP, or they are not a decomposition
of the label and an attributor cannot be held to them.

Hydrogens are the trap. ``_CalcCrippenContribs`` types them separately, the
audit works on heavy-atom graphs, and dropping the hydrogen terms leaves a sum
that is wrong by between 0.25 and 2.4 logP units on ordinary drug-like
molecules -- large, silent, and in the same direction every time, so it looks
like a calibration offset rather than a bug.
"""
from __future__ import annotations

import pytest

Chem = pytest.importorskip("rdkit.Chem")

from rdkit.Chem import Crippen  # noqa: E402

from molsanity.audit.groundtruth import attribution_direction_scores  # noqa: E402
from molsanity.data.crippen import (CrippenUnavailable,  # noqa: E402
                                    atom_logp_contributions,
                                    mixed_sign_fraction, signed_ground_truth)

SMILES = [
    "CC(=O)Oc1ccccc1C(=O)O",            # aspirin
    "CCO",                               # ethanol
    "c1ccccc1",                          # benzene
    "CC(C)Cc1ccc(cc1)C(C)C(=O)O",        # ibuprofen
    "ClCCl",                             # dichloromethane
    "CN1C=NC2=C1C(=O)N(C(=O)N2C)C",      # caffeine
    "CC(N)C(=O)O",                       # alanine
    "OCC1OC(O)C(O)C(O)C1O",              # glucose
    "c1ccc2c(c1)cccc2",                  # naphthalene
    "CCCCCCCC",                          # octane
]


@pytest.mark.parametrize("smi", SMILES)
def test_the_contributions_sum_to_the_label(smi):
    """The property that makes this a ground truth rather than a heuristic."""
    mol = Chem.MolFromSmiles(smi)
    vals = atom_logp_contributions(mol)
    assert len(vals) == mol.GetNumAtoms(), "one value per heavy atom"
    assert sum(vals) == pytest.approx(Crippen.MolLogP(mol), abs=1e-6)


def test_dropping_hydrogens_breaks_the_additivity():
    """Pins the specific mistake, so a refactor cannot reintroduce it quietly.

    Without the hydrogen terms the sum is wrong by a large amount that varies
    by molecule, so it cannot be absorbed into an intercept. It does not even
    keep one sign: hydroxyl hydrogens contribute negatively, so glucose's gap
    runs the other way from octane's. A first version of this test asserted
    every gap was positive and failed on glucose, which is the useful kind of
    failure -- the asymmetry is the reason the terms have to be attributed per
    atom rather than corrected for globally.
    """
    from rdkit.Chem import rdMolDescriptors

    gaps = []
    for smi in SMILES:
        mol = Chem.MolFromSmiles(smi)
        heavy_only = sum(c[0] for c in
                         rdMolDescriptors._CalcCrippenContribs(mol))
        gaps.append(Crippen.MolLogP(mol) - heavy_only)
    assert all(abs(g) > 0.2 for g in gaps), (
        "the hydrogen terms are not negligible; if this now passes with tiny "
        "gaps, RDKit's behaviour changed and the folding needs rechecking")
    assert max(gaps) - min(gaps) > 0.5, (
        "the gap varies by molecule, so it cannot be absorbed into an "
        "intercept and must be attributed per atom")
    assert min(gaps) < 0 < max(gaps), (
        "the gap changes sign across molecules, so no global correction can "
        "stand in for attributing the hydrogen terms")


def test_the_target_carries_both_signs():
    """A single-signed target cannot test direction at all.

    If every atom pushed the same way, ranking by magnitude would recover the
    direction for free and a direction-aware attributor would be
    indistinguishable from a magnitude-only one.
    """
    mols = [Chem.MolFromSmiles(s) for s in SMILES]
    frac = mixed_sign_fraction(mols)
    assert frac > 0.5, (
        f"only {frac:.0%} of molecules carry both signs; this arm cannot "
        "support a direction claim")
    gt = signed_ground_truth(Chem.MolFromSmiles("CC(=O)Oc1ccccc1C(=O)O"))
    assert gt["n_positive"] > 0 and gt["n_negative"] > 0
    assert gt["signs_mixed"]


def test_a_molecule_rdkit_cannot_type_is_refused_not_zeroed():
    """Zero is a real contribution value, so a failure must not look like one."""
    with pytest.raises(CrippenUnavailable):
        atom_logp_contributions(None)


# ---------------------------------------------------------------- the metric
def test_direction_is_undefined_without_a_signed_attribution():
    """A non-negative mask has nothing to say about sign.

    Scoring it at chance would let a method that cannot answer be averaged in
    with methods that can -- the defect that put PGExplainer, Saliency and
    GNNExplainer in the signed column before the SIGNED_METHODS set was
    established empirically.
    """
    assert attribution_direction_scores(None, [0.1, -0.2, 0.3]) is None


def test_a_perfect_direction_scores_one():
    gt = [0.5, -0.3, 0.2, -0.8]
    out = attribution_direction_scores([2.0, -1.0, 0.5, -3.0], gt)
    assert out["sign_agreement"] == pytest.approx(1.0)
    assert out["weighted_sign_agreement"] == pytest.approx(1.0)
    assert out["n_scored"] == 4


def test_an_inverted_direction_scores_zero():
    gt = [0.5, -0.3, 0.2, -0.8]
    out = attribution_direction_scores([-2.0, 1.0, -0.5, 3.0], gt)
    assert out["sign_agreement"] == pytest.approx(0.0)
    assert out["weighted_sign_agreement"] == pytest.approx(0.0)


def test_the_chance_baseline_exposes_a_constant_sign_attribution():
    """Sign agreement has no fixed null, and the number alone would mislead.

    Here nine of ten atoms push the same way, so an attribution that is simply
    positive everywhere -- carrying no information -- scores 0.9. Without the
    baseline beside it that reads as near-perfect direction recovery.
    """
    gt = [0.4] * 9 + [-0.4]
    out = attribution_direction_scores([1.0] * 10, gt)
    assert out["sign_agreement"] == pytest.approx(0.9)
    assert out["chance"] == pytest.approx(0.9), (
        "the baseline must equal what a constant-sign attribution achieves")


def test_atoms_with_no_direction_to_recover_are_excluded():
    """A zero contribution has no sign; counting it either way is a guess."""
    gt = [0.5, 0.0, 0.0, -0.8]
    out = attribution_direction_scores([1.0, -1.0, 1.0, -1.0], gt)
    assert out["n_scored"] == 2
    assert out["sign_agreement"] == pytest.approx(1.0)


def test_weighting_counts_the_atoms_that_move_the_label():
    """Right on a near-zero carbon is not worth as much as right on a chlorine."""
    gt = [0.01, 0.01, 0.01, -5.0]
    # Correct on the three negligible atoms, wrong on the one that matters.
    out = attribution_direction_scores([1.0, 1.0, 1.0, 1.0], gt)
    assert out["sign_agreement"] == pytest.approx(0.75)
    assert out["weighted_sign_agreement"] < 0.02


def test_it_runs_on_a_real_molecule_end_to_end():
    mol = Chem.MolFromSmiles("CC(C)Cc1ccc(cc1)C(C)C(=O)O")
    gt = signed_ground_truth(mol)["values"]
    # A magnitude-only attributor, signed positive everywhere: it should land
    # at the chance baseline, not above it.
    out = attribution_direction_scores([abs(v) + 0.01 for v in gt], gt)
    assert out["sign_agreement"] == pytest.approx(out["chance"], abs=1e-9)


def test_the_additivity_check_compares_against_rdkits_own_logp():
    """A check that compares a number with itself passes forever.

    ``total`` is the sum of ``values``, so ``sum(values) == total`` is vacuous
    and would have read as a passing additivity guard for the life of the arm.
    The only independent quantity is RDKit's ``Crippen.MolLogP``, which is what
    the arm must be checked against.
    """
    from rdkit import Chem
    from rdkit.Chem import Crippen

    from molsanity.data.crippen import signed_ground_truth

    for smiles in ("CC(C)Cc1ccc(cc1)C(C)C(=O)O", "c1ccccc1Cl",
                   "OC[C@H]1OC(O)[C@H](O)[C@@H](O)[C@@H]1O"):
        mol = Chem.MolFromSmiles(smiles)
        gt = signed_ground_truth(mol)
        assert "mol_logp" in gt, (
            "without an independently computed label there is nothing to "
            "check the per-atom decomposition against")
        assert gt["mol_logp"] == pytest.approx(Crippen.MolLogP(mol))
        assert gt["total"] == pytest.approx(gt["mol_logp"], abs=1e-9)


def test_the_arm_refuses_to_build_when_additivity_fails():
    """The premise is checked by the run that uses it, not by this file alone."""
    import molsanity.data.crippen_arm as arm_mod

    from molsanity.data import crippen as crippen_mod

    real = crippen_mod.signed_ground_truth

    def broken(mol):
        gt = real(mol)
        # The decomposition no longer sums to the label: the arm's entire
        # justification is gone and it must refuse rather than audit.
        return {**gt, "mol_logp": gt["mol_logp"] + 1.0}

    import torch
    from torch_geometric.utils import from_smiles

    g = from_smiles("CC(C)Cc1ccc(cc1)C(C)C(=O)O")
    g.x = g.x.float()
    g.edge_attr = g.edge_attr.float()

    crippen_mod.signed_ground_truth = broken
    try:
        with pytest.raises(ValueError, match="do not sum to the label"):
            arm_mod.build_crippen_arm([g], max_graphs=1)
    finally:
        crippen_mod.signed_ground_truth = real


def test_the_build_reports_its_additivity_residual_to_the_caller():
    """The invariant must survive in the artifact, not only in a log line.

    ``build_crippen_arm`` raises when additivity fails, which protects the
    run. It does not, by itself, leave any record of how close the margin
    was on a run that passed -- so a reader of the cached dataset has to take
    the claim on trust. The build fills ``stats`` instead, and the loader
    writes it into provenance.json.
    """
    from torch_geometric.utils import from_smiles

    from molsanity.data.crippen_arm import build_crippen_arm

    graphs = []
    for smiles in ("CC(C)Cc1ccc(cc1)C(C)C(=O)O", "c1ccccc1Cl",
                   "CN1C=NC2=C1C(=O)N(C)C(=O)N2C"):
        g = from_smiles(smiles)
        g.x = g.x.float()
        g.edge_attr = g.edge_attr.float()
        graphs.append(g)

    stats: dict = {}
    built = build_crippen_arm(graphs, max_graphs=len(graphs), min_atoms=1,
                              stats=stats)
    assert built, "fixture molecules should survive filtering"
    assert stats["n_graphs"] == len(built)
    assert "worst_additivity_residual" in stats
    assert stats["worst_additivity_residual"] <= stats["additivity_tolerance"]
    # Counters are reported even when nothing was skipped, so a zero is
    # distinguishable from a key that was never written.
    for key in ("n_skipped_unparsed", "n_skipped_untypable",
                "n_skipped_single_signed", "n_skipped_too_small"):
        assert key in stats


def test_the_cached_arm_carries_its_measured_residual():
    """The committed provenance must show the invariant was measured."""
    import json
    from pathlib import Path

    prov = (Path(__file__).resolve().parents[1] / "data" / "CrippenLogP"
            / "provenance.json")
    if not prov.exists():
        pytest.skip("CrippenLogP cache not built in this checkout")
    build = json.loads(prov.read_text()).get("build")
    assert build, (
        "the cached arm records no build stats, so its additivity claim "
        "rests on nothing a reader of the artifact can check")
    assert build["worst_additivity_residual"] <= build["additivity_tolerance"]
